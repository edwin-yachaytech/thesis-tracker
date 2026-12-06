"""Prueba de extremo a extremo con un navegador real (Playwright).

Un estudiante y un tutor, en sesiones separadas, recorren todo el flujo: crear el proyecto, invitar por correo,
aceptar, entregar, pedir cambios, aprobar y pasar de Titulación 1 a Titulación 2. Guarda capturas en docs/capturas.

Requisitos (solo para esta prueba):  pip install playwright   y   python -m playwright install chromium
Uso:  python scripts/e2e.py
Variables: CHROMIUM_PATH (ruta de un Chromium ya instalado), SHOTS_DIR (carpeta de capturas), PORT.
"""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PORT = os.environ.get('PORT', '8765')
BASE = f'http://127.0.0.1:{PORT}'
SHOTS = Path(os.environ.get('SHOTS_DIR', ROOT / 'docs' / 'capturas'))
SHOTS.mkdir(parents=True, exist_ok=True)
PASSWORD = 'Clave1234!'
steps = []


def step(text):
    steps.append(text)
    print(f'[OK] {text}')


def start_server(db_path):
    env = dict(os.environ, DATABASE_URL=f'sqlite:///{db_path}', PUBLIC_URL=BASE, BCRYPT_ROUNDS='4',
               APP_ENV='development', EMAIL_BACKEND='console')
    proc = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--port', PORT], cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            urllib.request.urlopen(f'{BASE}/api/health', timeout=1)
            return proc
        except Exception:
            time.sleep(0.5)
    proc.kill()
    raise RuntimeError('El servidor no arrancó')


def sign_up(page, name, email):
    page.goto(f'{BASE}/#/ingresar')
    page.get_by_role('tab', name='Soy nuevo').click()
    page.get_by_label('Nombre y apellido').fill(name)
    page.get_by_label('Correo').fill(email)
    page.get_by_label('Contraseña').fill(PASSWORD)
    page.get_by_role('button', name='Crear cuenta').click()


def milestone(page, title):
    return page.locator('li.milestone', has=page.get_by_role('heading', name=title))


def main():
    db = Path(tempfile.mkdtemp()) / 'e2e.db'
    server = start_server(db)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or None, args=['--no-sandbox'])
            view = {'width': 1280, 'height': 860}
            student = browser.new_context(viewport=view).new_page()
            tutor = browser.new_context(viewport=view).new_page()
            stranger = browser.new_context(viewport=view).new_page()

            # 1. El estudiante crea su cuenta y su proyecto
            sign_up(student, 'Ana Estudiante', 'ana@example.com')
            expect(student.get_by_role('heading', name='Crea tu proyecto de titulación')).to_be_visible()
            student.screenshot(path=SHOTS / '01_crear_proyecto.png')
            student.get_by_label('Título del trabajo').fill('Sistema web para el seguimiento de titulación')
            student.get_by_label('Descripción').fill('Un sistema donde el tutor revisa los hitos de Titulación 1 y 2.')
            student.get_by_role('button', name='Crear proyecto').click()
            expect(student.get_by_role('heading', name='Tu tutor')).to_be_visible()
            step('El estudiante crea su cuenta y su proyecto')

            # 2. Invita a su tutor por correo
            student.get_by_label('Correo del tutor').fill('luis@example.com')
            student.get_by_label('Mensaje').fill('Hola profe, ¿me acompañas con mi trabajo de titulación?')
            student.get_by_role('button', name='Enviar invitación').click()
            expect(student.get_by_text('Invitaste a')).to_be_visible()
            link = student.get_by_label('Enlace de la invitación').input_value()
            assert '/#/invitaciones/' in link
            student.screenshot(path=SHOTS / '02_invitacion_enviada.png')
            step('El estudiante invita al tutor y obtiene el enlace de respaldo')

            # 3. Alguien con otro correo abre el enlace: se le advierte y no puede aceptar
            sign_up(stranger, 'Beto Curioso', 'beto@example.com')
            stranger.goto(link)
            expect(stranger.get_by_text('la invitación es para')).to_be_visible()
            expect(stranger.get_by_role('button', name='Aceptar ser su tutor')).to_have_count(0)
            step('Un correo distinto no puede aceptar la invitación')

            # 4. El tutor abre el enlace, crea su cuenta y acepta
            tutor.goto(link)
            expect(tutor.get_by_text('Te invitaron a ser tutor')).to_be_visible()
            tutor.get_by_label('Nombre y apellido').fill('Luis Tutor')
            tutor.get_by_label('Correo').fill('luis@example.com')
            tutor.get_by_label('Contraseña').fill(PASSWORD)
            tutor.get_by_role('button', name='Crear cuenta').click()
            expect(tutor.get_by_role('heading', name='Ana Estudiante te invita a ser su tutor')).to_be_visible()
            expect(tutor.get_by_text('Hola profe')).to_be_visible()
            tutor.screenshot(path=SHOTS / '03_invitacion_tutor.png')
            tutor.get_by_role('button', name='Aceptar ser su tutor').click()
            expect(tutor.get_by_text('Estudiante: Ana Estudiante')).to_be_visible()
            expect(tutor.get_by_role('heading', name='Titulación 1')).to_be_visible()
            tutor.screenshot(path=SHOTS / '04_tutor_proyecto.png', full_page=True)
            step('El tutor acepta; el proyecto queda activo con los hitos estándar')

            # 5. El estudiante ve a su tutor y entrega el primer hito
            student.reload()
            expect(student.get_by_text('Tu tutor en Titulación 1 y 2')).to_be_visible()
            expect(student.get_by_text('Luis Tutor')).to_be_visible()
            m1 = milestone(student, '1. Estado del arte')
            m1.get_by_role('button', name='Entregar').click()
            student.get_by_label('Enlace a tu documento').fill('https://drive.example.com/estado-del-arte-v1')
            student.get_by_label('Nota para tu tutor').fill('Primera versión de la revisión de literatura')
            student.get_by_role('button', name='Entregar versión 1').click()
            expect(m1.get_by_text('En revisión')).to_be_visible()
            student.screenshot(path=SHOTS / '05_estudiante_entrega.png', full_page=True)
            step('El estudiante entrega la versión 1 del primer hito')

            # 6. El tutor ve la cola de revisiones y pide cambios
            tutor.get_by_role('link', name='Mis estudiantes').click()
            expect(tutor.get_by_role('heading', name='Por revisar')).to_be_visible()
            expect(tutor.get_by_text('1. Estado del arte').or_(tutor.get_by_text('Estado del arte')).first).to_be_visible()
            tutor.screenshot(path=SHOTS / '06_panel_tutor.png', full_page=True)
            tutor.get_by_role('link', name='Revisar', exact=True).click()
            expect(tutor.get_by_role('dialog')).to_be_visible()
            tutor.get_by_label('Comentario').fill('Falta la tabla de comparación de trabajos relacionados.')
            tutor.screenshot(path=SHOTS / '07_tutor_revisa.png')
            tutor.get_by_role('button', name='Pedir cambios').click()
            expect(milestone(tutor, '1. Estado del arte').get_by_text('Cambios solicitados')).to_be_visible()
            step('El tutor pide cambios con un comentario')

            # 7. El estudiante corrige y vuelve a entregar; el tutor aprueba
            student.reload()
            m1 = milestone(student, '1. Estado del arte')
            expect(m1.get_by_text('Cambios solicitados')).to_be_visible()
            m1.get_by_role('button', name='Corregir y entregar').click()
            expect(student.get_by_text('Falta la tabla de comparación')).to_be_visible()
            student.get_by_label('Enlace a tu documento').fill('https://drive.example.com/estado-del-arte-v2')
            student.get_by_role('button', name='Entregar versión 2').click()
            expect(m1.get_by_text('En revisión')).to_be_visible()
            tutor.reload()
            milestone(tutor, '1. Estado del arte').get_by_role('button', name='Revisar entrega').click()
            tutor.get_by_role('button', name='Aprobar').click()
            expect(milestone(tutor, '1. Estado del arte').get_by_text('Aprobado')).to_be_visible()
            milestone(tutor, '1. Estado del arte').get_by_role('button', name='Historial (2)').click()
            expect(tutor.get_by_text('Versión 2').first).to_be_visible()
            tutor.screenshot(path=SHOTS / '08_historial_y_avance.png', full_page=True)
            step('Segunda versión aprobada; el historial conserva ambas versiones')

            # 8. Segundo hito de Titulación 1 y cambio de etapa
            expect(tutor.get_by_role('button', name='Pasar a Titulación 2')).to_be_disabled()
            student.reload()
            m2 = milestone(student, '2. Metodología')
            m2.get_by_role('button', name='Entregar').click()
            student.get_by_label('Enlace a tu documento').fill('https://drive.example.com/metodologia')
            student.get_by_role('button', name='Entregar versión 1').click()
            expect(m2.get_by_text('En revisión')).to_be_visible()
            tutor.reload()
            milestone(tutor, '2. Metodología').get_by_role('button', name='Revisar entrega').click()
            tutor.get_by_role('button', name='Aprobar').click()
            expect(tutor.get_by_role('button', name='Pasar a Titulación 2')).to_be_enabled()
            tutor.get_by_role('button', name='Pasar a Titulación 2').click()
            tutor.get_by_role('dialog').get_by_role('button', name='Pasar a Titulación 2').click()
            expect(tutor.get_by_text('Titulación 2').first).to_be_visible()
            student.reload()
            expect(milestone(student, '1. Desarrollo').get_by_role('button', name='Entregar')).to_be_visible()
            student.screenshot(path=SHOTS / '09_estudiante_titulacion2.png', full_page=True)
            step('El tutor pasa el proyecto a Titulación 2 y el estudiante ya puede entregar sus hitos')

            # 9. Vista móvil
            mobile = browser.new_context(viewport={'width': 390, 'height': 844}).new_page()
            mobile.goto(f'{BASE}/#/ingresar')
            mobile.get_by_label('Correo').fill('ana@example.com')
            mobile.get_by_label('Contraseña').fill(PASSWORD)
            mobile.get_by_role('button', name='Ingresar', exact=True).last.click()
            expect(mobile.get_by_text('Tu tutor en Titulación 1 y 2')).to_be_visible()
            mobile.screenshot(path=SHOTS / '10_movil.png', full_page=True)
            step('La vista móvil carga sin errores')

            browser.close()
    finally:
        server.kill()
    print(f'\n{len(steps)} pasos de extremo a extremo aprobados. Capturas en {SHOTS}')


if __name__ == '__main__':
    main()
