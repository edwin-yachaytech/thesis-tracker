"""Mide el tiempo de respuesta de las lecturas (meta del proyecto: percentil 95 menor a 300 ms).

Crea una base de prueba con un tutor, 40 proyectos y 200 hitos, arranca la API de verdad (uvicorn) y hace
100 peticiones por endpoint de lectura. El registro y el inicio de sesión no se miden: bcrypt es lento a propósito.

    python scripts/measure_latency.py                      # SQLite temporal
    python scripts/measure_latency.py mysql+pymysql://root@127.0.0.1/tt_latencia   # MySQL (la base debe existir)

Es una medición local: refleja tu computador, no un servidor de producción.
"""
import os
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
PORT, N, PROJECTS = '8766', 100, 40
URL = sys.argv[1] if len(sys.argv) > 1 else f'sqlite:///{Path(tempfile.mkdtemp()) / "lat.db"}'
os.environ.update(DATABASE_URL=URL, BCRYPT_ROUNDS='4', APP_ENV='development', PUBLIC_URL=f'http://127.0.0.1:{PORT}')


def populate():
    from sqlalchemy import select

    from app import database, models, services
    from app.models import User
    from app.security import hash_password

    database.init_db()
    with database.SessionLocal() as db:
        for table in reversed(models.Base.metadata.sorted_tables):
            if table.name != 'milestone_templates':
                db.execute(table.delete())
        db.commit()
        tutor = User(email='tutor@example.com', username='tutor', full_name='Tutor Medición', password_hash=hash_password('Clave1234!'))
        db.add(tutor)
        db.commit()
        for i in range(PROJECTS):
            student = User(email=f'e{i}@example.com', username=f'e{i}', full_name=f'Estudiante {i}', password_hash=hash_password('Clave1234!'))
            db.add(student)
            db.commit()
            project = services.create_project(db, student, f'Proyecto de medición {i}', None)
            _, token = services.create_invitation(db, project, student, tutor.email, None)
            services.accept_invitation(db, services.get_invitation_by_token(db, token), tutor)
            first = services.get_project(db, project.id).milestones[0]
            services.submit(db, first, student, f'https://drive.example.com/{i}', 'v1')
        return db.scalar(select(models.Project.id).order_by(models.Project.id)), db.scalar(select(models.Milestone.id).order_by(models.Milestone.id))


def main():
    import httpx

    project_id, milestone_id = populate()
    server = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--port', PORT], cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(f'http://127.0.0.1:{PORT}/api/health', timeout=1)
                break
            except Exception:
                time.sleep(0.5)
        with httpx.Client(base_url=f'http://127.0.0.1:{PORT}', timeout=10) as c:
            tutor = {'Authorization': 'Bearer ' + c.post('/api/auth/login', json={'email': 'tutor@example.com', 'password': 'Clave1234!'}).json()['access_token']}
            student = {'Authorization': 'Bearer ' + c.post('/api/auth/login', json={'email': 'e0@example.com', 'password': 'Clave1234!'}).json()['access_token']}
            checks = [
                ('GET /api/health', '/api/health', {}),
                ('GET /api/auth/me', '/api/auth/me', student),
                ('GET /api/projects/mine (estudiante)', '/api/projects/mine', student),
                ('GET /api/projects/{id} (tutor)', f'/api/projects/{project_id}', tutor),
                ('GET /api/milestones/{id}', f'/api/milestones/{milestone_id}', tutor),
                ('GET /api/dashboard/supervisor (40 proyectos)', '/api/dashboard/supervisor', tutor),
            ]
            print(f'Base: {URL.split("://")[0]} | {PROJECTS} proyectos, {PROJECTS * 5} hitos | {N} peticiones por endpoint\n')
            print(f'{"Endpoint":<46}{"p50":>8}{"p95":>8}{"máx":>8}   (ms)')
            worst = 0.0
            for name, path, headers in checks:
                for _ in range(10):  # calentamiento
                    c.get(path, headers=headers)
                times = []
                for _ in range(N):
                    t0 = time.perf_counter()
                    r = c.get(path, headers=headers)
                    times.append((time.perf_counter() - t0) * 1000)
                    assert r.status_code == 200, (path, r.status_code)
                times.sort()
                p95 = times[int(0.95 * N) - 1]
                worst = max(worst, p95)
                print(f'{name:<46}{statistics.median(times):>8.1f}{p95:>8.1f}{times[-1]:>8.1f}')
            print(f'\nPeor percentil 95: {worst:.1f} ms -> {"cumple" if worst < 300 else "NO cumple"} la meta de 300 ms')
    finally:
        server.kill()


if __name__ == '__main__':
    main()
