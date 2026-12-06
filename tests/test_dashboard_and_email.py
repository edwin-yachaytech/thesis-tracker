"""Panel del tutor, correo por la API de Brevo y reglas de la base de datos."""
import json
from datetime import date, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError

import app.database as database
from app import emailer
from tests.conftest import invite_and_accept, milestone_by


def test_supervisor_dashboard_orders_by_urgency_and_lists_the_review_queue(student, tutor, make_user):
    first = invite_and_accept(student, tutor, 'Proyecto de Ana')
    beto = make_user('beto@example.com', 'Beto Estudiante')
    second = invite_and_accept(beto, tutor, 'Proyecto de Beto')
    # Ana entrega el hito 1; Beto entrega el hito 1 y tiene el hito 2 atrasado
    for actor, project in ((student, first), (beto, second)):
        actor.post(f'/milestones/{milestone_by(project, "T1", 1)["id"]}/submissions', {'url': 'https://drive.example.com/a'})
    tutor.patch(f'/milestones/{milestone_by(second, "T1", 2)["id"]}', {'due_date': str(date.today() - timedelta(days=3))})
    board = tutor.get('/dashboard/supervisor').json()
    assert [p['title'] for p in board['projects']] == ['Proyecto de Beto', 'Proyecto de Ana']   # atrasado primero
    assert board['projects'][0]['progress']['overdue'] == 1 and board['projects'][0]['pending_reviews'] == 1
    assert [q['student_name'] for q in board['review_queue']] == ['Ana Estudiante', 'Beto Estudiante']
    assert all(q['version'] == 1 for q in board['review_queue'])


def test_dashboard_is_empty_for_users_who_supervise_nobody(student):
    assert student.get('/dashboard/supervisor').json() == {'projects': [], 'review_queue': []}


def test_a_tutor_only_sees_their_own_students(student, tutor, make_user):
    invite_and_accept(student, tutor)
    other = make_user('otro@example.com')
    assert other.get('/dashboard/supervisor').json()['projects'] == []


def test_brevo_backend_sends_the_documented_request():
    seen = {}

    def handler(request: httpx.Request):
        seen['url'], seen['key'], seen['body'] = str(request.url), request.headers['api-key'], json.loads(request.content)
        return httpx.Response(201, json={'messageId': '<abc>'})

    backend = emailer.BrevoBackend('clave-de-prueba', 'remitente@example.com', 'Titulación',
                                   client=httpx.Client(transport=httpx.MockTransport(handler)))
    backend.send(emailer.build_invitation_email('luis@example.com', 'Ana', 'Mi proyecto', None, 'http://x/#/invitaciones/t'))
    assert seen['url'] == 'https://api.brevo.com/v3/smtp/email' and seen['key'] == 'clave-de-prueba'
    assert seen['body']['sender'] == {'name': 'Titulación', 'email': 'remitente@example.com'}
    assert seen['body']['to'] == [{'email': 'luis@example.com'}] and 'Ana' in seen['body']['subject']
    assert seen['body']['htmlContent'] and seen['body']['textContent']


def test_brevo_errors_are_raised_so_the_api_can_report_them():
    backend = emailer.BrevoBackend('k', 's@example.com', 'N', client=httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(401, json={'message': 'Key not found'}))))
    with pytest.raises(httpx.HTTPStatusError):
        backend.send(emailer.build_invitation_email('luis@example.com', 'Ana', 'P', None, 'http://x'))


def test_invitation_email_escapes_html_from_user_input():
    mail = emailer.build_invitation_email('luis@example.com', 'Ana <script>', 'P & Q', '<b>hola</b>', 'http://x')
    assert '<script>' not in mail.html and '&lt;script&gt;' in mail.html and '&amp;' in mail.html


def test_health_endpoint(client):
    body = client.get('/api/health').json()
    assert body['status'] == 'ok' and body['database'] in ('sqlite', 'mysql')


# ---- reglas que debe imponer la base de datos, sin pasar por la API ----------------------------
def _insert_user(conn, email):
    conn.execute(text("INSERT INTO users (email, username, full_name, password_hash) VALUES (:e, :u, 'X Y', 'h')"),
                 {'e': email, 'u': email.split('@')[0]})
    return conn.execute(text('SELECT id FROM users WHERE email = :e'), {'e': email}).scalar()


@pytest.mark.parametrize('rule,statement', [
    ('un proyecto abierto por estudiante',
     "INSERT INTO projects (student_id, title) VALUES ({a}, 'Segundo')"),
    ('estudiante no puede ser su propio tutor',
     "INSERT INTO projects (student_id, supervisor_id, title, status) VALUES ({b}, {b}, 'X', 'active')"),
    ('proyecto activo exige tutor',
     "INSERT INTO projects (student_id, title, status) VALUES ({b}, 'X', 'active')"),
])
def test_database_rejects_invalid_projects(rule, statement):
    with database.engine.begin() as conn:
        a, b = _insert_user(conn, 'a@x.com'), _insert_user(conn, 'b@x.com')
        conn.execute(text("INSERT INTO projects (student_id, title) VALUES (:a, 'Primero')"), {'a': a})
    with pytest.raises((IntegrityError, OperationalError)):
        with database.engine.begin() as conn:
            conn.execute(text(statement.format(a=a, b=b)))


def test_database_blocks_deleting_a_user_who_has_a_project():
    with database.engine.begin() as conn:
        a = _insert_user(conn, 'a@x.com')
        conn.execute(text("INSERT INTO projects (student_id, title) VALUES (:a, 'Primero')"), {'a': a})
    with pytest.raises((IntegrityError, OperationalError)):
        with database.engine.begin() as conn:
            conn.execute(text('DELETE FROM users WHERE id = :a'), {'a': a})
