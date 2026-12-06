"""Envío de correos. En desarrollo se imprimen en consola; en producción se usa la API HTTPS de Brevo.

No se usa SMTP: Render bloquea los puertos 25, 465 y 587 en los servicios web gratuitos.
"""
import html
import logging
from dataclasses import dataclass

import httpx

from app.config import settings

log = logging.getLogger('thesis_tracker.email')
BREVO_URL = 'https://api.brevo.com/v3/smtp/email'


@dataclass
class Email:
    to: str
    subject: str
    text: str
    html: str


class ConsoleBackend:
    """Guarda los correos en memoria y los imprime. Las pruebas leen `sent`."""

    def __init__(self) -> None:
        self.sent: list[Email] = []

    def send(self, email: Email) -> None:
        self.sent.append(email)
        log.warning('CORREO (modo consola) a %s | %s\n%s', email.to, email.subject, email.text)
        print(f'\n--- CORREO (modo consola) ---\nPara: {email.to}\nAsunto: {email.subject}\n{email.text}\n-----------------------------\n')


class BrevoBackend:
    """Envía por la API HTTPS de Brevo: POST /v3/smtp/email con la cabecera api-key."""

    def __init__(self, api_key: str, sender_email: str, sender_name: str, client: httpx.Client | None = None) -> None:
        self.api_key = api_key
        self.sender = {'name': sender_name, 'email': sender_email}
        self.client = client or httpx.Client(timeout=10)

    def send(self, email: Email) -> None:
        response = self.client.post(
            BREVO_URL,
            headers={'api-key': self.api_key, 'accept': 'application/json', 'content-type': 'application/json'},
            json={
                'sender': self.sender,
                'to': [{'email': email.to}],
                'subject': email.subject,
                'htmlContent': email.html,
                'textContent': email.text,
            },
        )
        response.raise_for_status()


def _build_backend():
    if settings.email_backend == 'brevo':
        if not settings.brevo_api_key:
            raise RuntimeError('EMAIL_BACKEND=brevo requiere BREVO_API_KEY')
        return BrevoBackend(settings.brevo_api_key, settings.email_from, settings.email_from_name)
    return ConsoleBackend()


backend = _build_backend()


def build_invitation_email(to: str, student_name: str, project_title: str, message: str | None, url: str) -> Email:
    esc = html.escape
    note_text = f'\nMensaje de {student_name}:\n"{message}"\n' if message else ''
    text = (
        f'Hola,\n\n{student_name} te invita a ser su tutor del trabajo de titulación '
        f'"{project_title}".\n{note_text}\n'
        f'Para responder, abre este enlace e inicia sesión con este correo ({to}):\n{url}\n\n'
        f'Si no conoces a {student_name} o no quieres participar, ignora este mensaje: la invitación vence sola.'
    )
    note_html = f'<p style="margin:12px 0;padding:10px;background:#f3f4f6"><em>{esc(message)}</em></p>' if message else ''
    body = (
        f'<p>Hola,</p><p><strong>{esc(student_name)}</strong> te invita a ser su tutor del trabajo de '
        f'titulación <strong>{esc(project_title)}</strong>.</p>{note_html}'
        f'<p>Para responder, abre este enlace e inicia sesión con este correo ({esc(to)}):</p>'
        f'<p><a href="{esc(url)}">{esc(url)}</a></p>'
        f'<p style="color:#6b7280">Si no conoces a {esc(student_name)} o no quieres participar, ignora este mensaje: '
        f'la invitación vence sola.</p>'
    )
    return Email(to=to, subject=f'{student_name} te invita a ser su tutor de titulación', text=text, html=body)


def send(email: Email) -> None:
    backend.send(email)
