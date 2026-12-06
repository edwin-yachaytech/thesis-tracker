"""Fixtures: base de datos limpia por prueba (SQLite en memoria o MySQL) y actores con sesión."""
import os

os.environ.setdefault('ALLOWED_EMAIL_DOMAIN', '')  # sin restricción de dominio salvo en la prueba específica
os.environ.setdefault('BCRYPT_ROUNDS', '4')  # contraseñas rápidas solo en las pruebas

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

import app.database as database
from app import emailer, models, security

TEST_URL = os.environ.get('TEST_DATABASE_URL', 'sqlite://')
PASSWORD = 'Clave1234!'


@pytest.fixture(scope='session', autouse=True)
def _schema():
    database.configure(TEST_URL)
    with database.engine.begin() as conn:
        conn.execute(text('DROP VIEW IF EXISTS v_project_progress'))
    models.Base.metadata.drop_all(database.engine)
    database.init_db()
    yield


@pytest.fixture(autouse=True)
def _clean(_schema):
    with database.engine.begin() as conn:
        for table in reversed(models.Base.metadata.sorted_tables):
            if table.name != 'milestone_templates':
                conn.execute(table.delete())
    security.login_limiter.reset()
    emailer.backend = emailer.ConsoleBackend()
    yield


@pytest.fixture
def client():
    from app.main import app
    return TestClient(app)


class Actor:
    """Un usuario con sesión iniciada que habla con la API."""

    def __init__(self, client, email, name, tokens):
        self.client, self.email, self.name = client, email, name
        self.access, self.refresh = tokens['access_token'], tokens['refresh_token']
        self.id = client.get('/api/auth/me', headers=self.headers).json()['user']['id']

    @property
    def headers(self):
        return {'Authorization': f'Bearer {self.access}'}

    def request(self, method, url, **kw):
        return self.client.request(method, '/api' + url, headers=self.headers, **kw)

    def get(self, url, **kw):
        return self.request('GET', url, **kw)

    def post(self, url, json=None, **kw):
        return self.request('POST', url, json=json, **kw)

    def patch(self, url, json=None, **kw):
        return self.request('PATCH', url, json=json, **kw)

    def delete(self, url, **kw):
        return self.request('DELETE', url, **kw)


@pytest.fixture
def make_user(client):
    def _make(email, name=None):
        name = name or email.split('@')[0].capitalize() + ' Prueba'
        assert client.post('/api/auth/register', json={'email': email, 'full_name': name, 'password': PASSWORD}).status_code == 201
        tokens = client.post('/api/auth/login', json={'email': email, 'password': PASSWORD}).json()
        return Actor(client, email, name, tokens)
    return _make


@pytest.fixture
def student(make_user):
    return make_user('ana@example.com', 'Ana Estudiante')


@pytest.fixture
def tutor(make_user):
    return make_user('luis@example.com', 'Luis Tutor')


def invite_and_accept(student, tutor, title='Sistema de seguimiento'):
    """Recorrido completo: el estudiante crea el proyecto, invita y el tutor acepta. Devuelve el proyecto."""
    project = student.post('/projects', {'title': title}).json()
    created = student.post(f'/projects/{project["id"]}/invitations', {'email': tutor.email}).json()
    token = created['invite_url'].rsplit('/', 1)[-1]
    accepted = tutor.post(f'/invitations/{token}/accept')
    assert accepted.status_code == 200, accepted.text
    return accepted.json()


@pytest.fixture
def active_project(student, tutor):
    return invite_and_accept(student, tutor)


def milestone_by(project, stage, position):
    return next(m for m in project['milestones'] if m['stage'] == stage and m['position'] == position)


def approve_all(student, tutor, project, stage):
    """Entrega y aprueba todos los hitos de una etapa."""
    for m in [m for m in project['milestones'] if m['stage'] == stage]:
        done = student.post(f'/milestones/{m["id"]}/submissions', {'url': 'https://drive.example.com/doc'})
        assert done.status_code == 201, done.text
        sub_id = done.json()['submissions'][-1]['id']
        reviewed = tutor.post(f'/submissions/{sub_id}/reviews', {'decision': 'approved'})
        assert reviewed.status_code == 201, reviewed.text
    return tutor.get(f'/projects/{project["id"]}').json()
