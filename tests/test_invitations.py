"""Invitación al tutor por correo: enviar, responder, vencer y cancelar."""
from datetime import timedelta

from sqlalchemy import select

import app.database as database
from app import emailer
from app.config import settings
from app.models import InvitationStatus, SupervisionInvitation, utcnow


def token_of(created):
    return created['invite_url'].rsplit('/', 1)[-1]


def make_project(student):
    return student.post('/projects', {'title': 'Sistema de seguimiento'}).json()


def invite(student, project, email, message=None):
    return student.post(f'/projects/{project["id"]}/invitations', {'email': email, 'message': message})


def test_invitation_sends_an_email_with_the_link(student, tutor):
    project = make_project(student)
    r = invite(student, project, 'LUIS@example.com', 'Hola profe, ¿me acompañas?')
    assert r.status_code == 201
    body = r.json()
    assert body['email_sent'] is True and body['invitation']['status'] == 'pending'
    assert body['invitation']['invited_email'] == 'luis@example.com'
    sent = emailer.backend.sent
    assert len(sent) == 1 and sent[0].to == 'luis@example.com'
    assert body['invite_url'] in sent[0].text and 'Hola profe' in sent[0].text
    assert '/#/invitaciones/' in body['invite_url']


def test_only_the_hash_of_the_invitation_token_is_stored(student, tutor):
    project = make_project(student)
    token = token_of(invite(student, project, tutor.email).json())
    with database.SessionLocal() as db:
        stored = db.scalars(select(SupervisionInvitation)).one()
    assert stored.token_hash != token and len(stored.token_hash) == 64


def test_email_failure_does_not_lose_the_invitation(student, tutor, monkeypatch):
    class Broken:
        def send(self, email):
            raise RuntimeError('proveedor caído')
    monkeypatch.setattr(emailer, 'backend', Broken())
    project = make_project(student)
    body = invite(student, project, tutor.email).json()
    assert body['email_sent'] is False and body['email_error'] and body['invite_url']
    assert student.get(f'/projects/{project["id"]}').json()['invitation']['status'] == 'pending'


def test_cannot_invite_yourself_or_stack_pending_invitations(student, tutor):
    project = make_project(student)
    assert invite(student, project, student.email).status_code == 400
    assert invite(student, project, tutor.email).status_code == 201
    assert invite(student, project, 'otro@example.com').status_code == 409


def test_only_the_student_can_invite_or_cancel(student, tutor, make_user):
    project = make_project(student)
    assert tutor.post(f'/projects/{project["id"]}/invitations', {'email': 'x@example.com'}).status_code == 403
    created = invite(student, project, tutor.email).json()
    assert tutor.post(f'/projects/{project["id"]}/invitations/{created["invitation"]["id"]}/cancel').status_code == 403
    assert make_user('beto@example.com').post(f'/projects/{project["id"]}/invitations', {'email': 'x@example.com'}).status_code == 403


def test_invitations_per_day_are_limited(student, monkeypatch):
    monkeypatch.setattr(settings, 'invitations_per_day', 2)
    project = make_project(student)
    for i in range(2):
        created = invite(student, project, f't{i}@example.com').json()
        student.post(f'/projects/{project["id"]}/invitations/{created["invitation"]["id"]}/cancel')
    assert invite(student, project, 't3@example.com').status_code == 429


def test_cancel_then_invite_someone_else(student, tutor):
    project = make_project(student)
    created = invite(student, project, tutor.email).json()
    cancelled = student.post(f'/projects/{project["id"]}/invitations/{created["invitation"]["id"]}/cancel')
    assert cancelled.json()['status'] == 'cancelled'
    assert student.post(f'/projects/{project["id"]}/invitations/{created["invitation"]["id"]}/cancel').status_code == 409
    assert invite(student, project, 'otro@example.com').status_code == 201


def test_info_shows_who_invited_and_whether_the_email_matches(student, tutor, make_user):
    project = make_project(student)
    token = token_of(invite(student, project, tutor.email, 'Hola').json())
    info = tutor.get(f'/invitations/{token}').json()
    assert info['student_name'] == 'Ana Estudiante' and info['project_title'] == 'Sistema de seguimiento'
    assert info['email_matches'] is True and info['is_own_project'] is False and info['message'] == 'Hola'
    assert make_user('beto@example.com').get(f'/invitations/{token}').json()['email_matches'] is False
    assert student.get(f'/invitations/{token}').json()['is_own_project'] is True


def test_unknown_token_is_404(tutor):
    assert tutor.get('/invitations/no-existe').status_code == 404
    assert tutor.post('/invitations/no-existe/accept').status_code == 404


def test_accepting_activates_the_project_and_copies_the_standard_milestones(student, tutor):
    project = make_project(student)
    token = token_of(invite(student, project, tutor.email).json())
    r = tutor.post(f'/invitations/{token}/accept')
    assert r.status_code == 200
    body = r.json()
    assert body['status'] == 'active' and body['my_role'] == 'supervisor'
    assert body['supervisor']['email'] == tutor.email and body['current_stage'] == 'T1'
    titles = [(m['stage'], m['title']) for m in body['milestones']]
    assert titles == [('T1', 'Estado del arte'), ('T1', 'Metodología'), ('T2', 'Desarrollo'),
                      ('T2', 'Resultados'), ('T2', 'Redacción del proyecto de titulación')]
    assert all(m['status'] == 'pending' for m in body['milestones'])
    assert tutor.get('/auth/me').json()['supervised_count'] == 1


def test_the_same_supervisor_follows_the_student_through_t1_and_t2(student, tutor):
    project = make_project(student)
    token = token_of(invite(student, project, tutor.email).json())
    tutor.post(f'/invitations/{token}/accept')
    after = student.get(f'/projects/{project["id"]}').json()
    assert after['supervisor']['id'] == tutor.id and {m['stage'] for m in after['milestones']} == {'T1', 'T2'}


def test_accept_requires_the_invited_email(student, tutor, make_user):
    project = make_project(student)
    token = token_of(invite(student, project, tutor.email).json())
    r = make_user('beto@example.com').post(f'/invitations/{token}/accept')
    assert r.status_code == 403 and 'luis@example.com' in r.json()['detail']
    assert student.post(f'/invitations/{token}/accept').status_code == 403   # ni el propio estudiante
    assert student.get(f'/projects/{project["id"]}').json()['status'] == 'awaiting_supervisor'


def test_a_used_invitation_cannot_be_reused(student, tutor):
    project = make_project(student)
    token = token_of(invite(student, project, tutor.email).json())
    assert tutor.post(f'/invitations/{token}/accept').status_code == 200
    assert tutor.post(f'/invitations/{token}/accept').status_code == 409
    assert tutor.post(f'/invitations/{token}/decline').status_code == 409
    assert invite(student, project, 'otro@example.com').status_code == 409   # ya tiene tutor


def test_declining_leaves_the_project_waiting_and_allows_inviting_another(student, tutor):
    project = make_project(student)
    token = token_of(invite(student, project, tutor.email).json())
    assert tutor.post(f'/invitations/{token}/decline').status_code == 200
    mine = student.get(f'/projects/{project["id"]}').json()
    assert mine['status'] == 'awaiting_supervisor' and mine['invitation']['status'] == 'declined'
    assert invite(student, project, 'otro@example.com').status_code == 201


def test_an_expired_invitation_cannot_be_answered(student, tutor):
    project = make_project(student)
    token = token_of(invite(student, project, tutor.email).json())
    with database.SessionLocal() as db:
        inv = db.scalars(select(SupervisionInvitation)).one()
        inv.expires_at = utcnow() - timedelta(minutes=1)
        db.commit()
    assert tutor.post(f'/invitations/{token}/accept').status_code == 410
    assert student.get(f'/projects/{project["id"]}').json()['invitation']['status'] == InvitationStatus.expired.value
    assert invite(student, project, tutor.email).status_code == 201   # se puede invitar de nuevo
