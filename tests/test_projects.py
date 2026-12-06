"""Creación del proyecto, acceso solo para sus miembros y archivo."""
import pytest

PROTECTED = [
    ('GET', '/api/auth/me'), ('POST', '/api/projects'), ('GET', '/api/projects/mine'), ('GET', '/api/projects/1'),
    ('POST', '/api/projects/1/archive'), ('POST', '/api/projects/1/advance-stage'),
    ('POST', '/api/projects/1/invitations'), ('POST', '/api/projects/1/invitations/1/cancel'),
    ('POST', '/api/projects/1/milestones'), ('GET', '/api/invitations/abc'), ('POST', '/api/invitations/abc/accept'),
    ('POST', '/api/invitations/abc/decline'), ('GET', '/api/milestones/1'), ('PATCH', '/api/milestones/1'),
    ('DELETE', '/api/milestones/1'), ('POST', '/api/milestones/1/submissions'), ('POST', '/api/submissions/1/reviews'),
    ('GET', '/api/dashboard/supervisor'),
]


@pytest.mark.parametrize('method,url', PROTECTED)
def test_every_protected_endpoint_returns_401_without_a_token(client, method, url):
    assert client.request(method, url, json={}).status_code == 401


def test_create_project_starts_waiting_for_a_supervisor(student):
    r = student.post('/projects', {'title': '  Sistema   de seguimiento ', 'description': 'Descripción'})
    assert r.status_code == 201
    body = r.json()
    assert body['title'] == 'Sistema de seguimiento'
    assert body['status'] == 'awaiting_supervisor' and body['current_stage'] == 'T1'
    assert body['supervisor'] is None and body['milestones'] == [] and body['my_role'] == 'student'


def test_project_validation(student):
    assert student.post('/projects', {'title': 'ab'}).status_code == 422
    assert student.post('/projects', {}).status_code == 422


def test_only_one_open_project_per_student(student):
    assert student.post('/projects', {'title': 'Primer proyecto'}).status_code == 201
    assert student.post('/projects', {'title': 'Segundo proyecto'}).status_code == 409


def test_mine_is_null_until_a_project_exists(student):
    assert student.get('/projects/mine').json() is None
    student.post('/projects', {'title': 'Primer proyecto'})
    assert student.get('/projects/mine').json()['title'] == 'Primer proyecto'
    assert student.get('/auth/me').json()['has_open_project'] is True


def test_archiving_frees_the_student_to_open_another_project(student):
    first = student.post('/projects', {'title': 'Primer proyecto'}).json()
    assert student.post(f'/projects/{first["id"]}/archive').json()['status'] == 'archived'
    assert student.get('/projects/mine').json() is None
    assert student.post('/projects', {'title': 'Segundo proyecto'}).status_code == 201


def test_archiving_cancels_the_pending_invitation(student, tutor):
    project = student.post('/projects', {'title': 'Primer proyecto'}).json()
    student.post(f'/projects/{project["id"]}/invitations', {'email': tutor.email})
    archived = student.post(f'/projects/{project["id"]}/archive').json()
    assert archived['status'] == 'archived'
    token_url = student.get(f'/projects/{project["id"]}').json()['invitation']
    assert token_url['status'] == 'cancelled'


def test_strangers_cannot_see_or_change_a_project(student, tutor, make_user):
    project = student.post('/projects', {'title': 'Primer proyecto'}).json()
    stranger = make_user('beto@example.com')
    assert stranger.get(f'/projects/{project["id"]}').status_code == 403
    assert stranger.post(f'/projects/{project["id"]}/archive').status_code == 403
    assert tutor.get(f'/projects/{project["id"]}').status_code == 403   # aún no es su tutor
    assert student.get('/projects/99999').status_code == 404


def test_only_the_student_can_archive(student, tutor, active_project):
    assert tutor.post(f'/projects/{active_project["id"]}/archive').status_code == 403
