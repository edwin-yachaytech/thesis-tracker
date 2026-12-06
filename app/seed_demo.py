"""Datos de demostración para presentar el sistema (solo desarrollo).

    python -m app.seed_demo            crea las cuentas y los proyectos de ejemplo
    python -m app.seed_demo --reset    borra todo el contenido antes de crearlo

Crea un tutor, tres estudiantes y un proyecto en cada etapa del flujo. Los correos son de example.com,
un dominio reservado para ejemplos, así que no existe ningún buzón real.
"""
import sys
from datetime import timedelta
from types import SimpleNamespace

from sqlalchemy import select

from app import database, models, services
from app.config import settings
from app.models import ReviewDecision, User
from app.security import hash_password

PASSWORD = 'Demo1234!'
ACCOUNTS = [
    ('luis@example.com', 'Luis Tutor'),
    ('ana@example.com', 'Ana Estudiante'),
    ('beto@example.com', 'Beto Estudiante'),
    ('carla@example.com', 'Carla Estudiante'),
]


def _user(db, email, name):
    user = User(email=email, username=email.split('@')[0], full_name=name, password_hash=hash_password(PASSWORD))
    db.add(user)
    db.commit()
    return user


def _activate(db, student, tutor, title, description):
    """El estudiante crea el proyecto, invita al tutor y el tutor acepta."""
    project = services.create_project(db, student, title, description)
    _, token = services.create_invitation(db, project, student, tutor.email, 'Hola profe, ¿me acompañas con mi titulación?')
    services.accept_invitation(db, services.get_invitation_by_token(db, token), tutor)
    return services.get_project(db, project.id)


def _by(project, stage, position):
    return next(m for m in project.milestones if m.stage.value == stage and m.position == position)


def _deliver(db, student, milestone_id, url, note=None):
    return services.submit(db, services.get_milestone(db, milestone_id), student, url, note)


def _review(db, tutor, milestone, decision, comment=None):
    last = milestone.submissions[-1]
    return services.review(db, db.get(models.Submission, last.id), tutor, decision, comment)


def _due(db, tutor, milestone_id, days_from_today):
    data = SimpleNamespace(title=None, description=None, clear_due_date=False,
                           due_date=services.today() + timedelta(days=days_from_today))
    services.update_milestone(db, services.get_milestone(db, milestone_id), tutor, data)


def seed(reset: bool = False) -> None:
    if settings.app_env == 'production':
        raise SystemExit('Los datos de demostración no se crean con APP_ENV=production.')
    database.init_db()
    with database.SessionLocal() as db:
        if reset:
            for table in reversed(models.Base.metadata.sorted_tables):
                if table.name != 'milestone_templates':
                    db.execute(table.delete())
            db.commit()
        if db.scalar(select(User.id).where(User.email == ACCOUNTS[0][0])):
            print('Ya existen los datos de demostración. Usa --reset para volver a crearlos.')
            return
        luis, ana, beto, carla = (_user(db, e, n) for e, n in ACCOUNTS)

        # Ana: Titulación 1 en curso (un hito aprobado tras pedir cambios, otro esperando revisión)
        p = _activate(db, ana, luis, 'Sistema web para el seguimiento de titulación',
                      'Un sistema donde el tutor revisa los hitos de Titulación 1 y 2.')
        m1, m2 = _by(p, 'T1', 1), _by(p, 'T1', 2)
        _deliver(db, ana, m1.id, 'https://drive.example.com/ana/estado-del-arte-v1', 'Primera versión de la revisión de literatura')
        m1 = _review(db, luis, services.load_milestone(db, m1.id), ReviewDecision.changes_requested,
                     'Falta la tabla de comparación de trabajos relacionados.')
        _deliver(db, ana, m1.id, 'https://drive.example.com/ana/estado-del-arte-v2', 'Agregué la tabla comparativa')
        _review(db, luis, services.load_milestone(db, m1.id), ReviewDecision.approved, 'Muy bien, aprobado.')
        _deliver(db, ana, m2.id, 'https://drive.example.com/ana/metodologia-v1', 'Metodología iterativa en cuatro fases')
        _due(db, luis, m2.id, 3)

        # Beto: ya en Titulación 2, con un hito atrasado esperando revisión
        p = _activate(db, beto, luis, 'Detección de anomalías en series de tiempo con redes neuronales', None)
        for position in (1, 2):
            milestone = _by(p, 'T1', position)
            _deliver(db, beto, milestone.id, f'https://github.com/beto/anomalias/t1-{position}')
            _review(db, luis, services.load_milestone(db, milestone.id), ReviewDecision.approved)
        services.advance_stage(db, services.get_project(db, p.id), luis)
        p = services.get_project(db, p.id)
        dev = _by(p, 'T2', 1)
        _deliver(db, beto, dev.id, 'https://github.com/beto/anomalias', 'Primer prototipo funcionando')
        _due(db, luis, dev.id, -4)

        # Carla: proyecto nuevo con una invitación pendiente a Luis (el tutor puede aceptarla en la demo)
        project = services.create_project(db, carla, 'Aplicación móvil para el control de inventarios', None)
        _, token = services.create_invitation(db, project, carla, luis.email, 'Profe, ¿me ayuda como tutor?')
        link = services.invitation_url(token)

    print('\nDatos de demostración creados.\n')
    print(f'  Contraseña de todas las cuentas: {PASSWORD}\n')
    print('  luis@example.com    Luis Tutor        supervisa a Ana y a Beto')
    print('  ana@example.com     Ana Estudiante    Titulación 1: un hito aprobado, otro en revisión')
    print('  beto@example.com    Beto Estudiante   Titulación 2: un hito atrasado esperando revisión')
    print('  carla@example.com   Carla Estudiante  proyecto nuevo con una invitación pendiente a Luis')
    print(f'\n  Enlace de la invitación de Carla (ábrelo con la sesión de Luis para aceptarla):\n  {link}\n')


if __name__ == '__main__':
    seed(reset='--reset' in sys.argv)
