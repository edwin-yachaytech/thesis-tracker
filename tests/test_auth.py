"""Registro, inicio de sesión, tokens, refresh con rotación y límites."""
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import select

import app.database as database
from app.config import settings
from app.models import RefreshToken
from tests.conftest import PASSWORD


def test_register_ok_and_never_returns_password(client):
    r = client.post('/api/auth/register', json={'email': 'Ana@Example.com', 'full_name': 'Ana  Pérez', 'password': PASSWORD})
    assert r.status_code == 201
    body = r.json()
    assert body['email'] == 'ana@example.com'          # el correo se guarda en minúsculas
    assert body['full_name'] == 'Ana Pérez'          # espacios repetidos normalizados
    assert 'password' not in str(body).lower() and 'hash' not in str(body).lower()


def test_register_duplicate_email_is_case_insensitive(client):
    client.post('/api/auth/register', json={'email': 'ana@example.com', 'full_name': 'Ana Uno', 'password': PASSWORD})
    r = client.post('/api/auth/register', json={'email': 'ANA@example.com', 'full_name': 'Ana Dos', 'password': PASSWORD})
    assert r.status_code == 409


def test_register_validation(client):
    base = {'email': 'ana@example.com', 'full_name': 'Ana Pérez', 'password': PASSWORD}
    assert client.post('/api/auth/register', json={**base, 'password': 'corta'}).status_code == 422
    assert client.post('/api/auth/register', json={**base, 'email': 'no-es-correo'}).status_code == 422
    assert client.post('/api/auth/register', json={**base, 'password': 'ñ' * 40}).status_code == 422  # 80 bytes > 72


def test_usernames_are_unique_when_emails_share_a_prefix(client):
    for domain in ('a.example.com', 'b.example.com'):
        r = client.post('/api/auth/register', json={'email': f'ana@{domain}', 'full_name': 'Ana Pérez', 'password': PASSWORD})
        assert r.status_code == 201
    names = {client.post('/api/auth/login', json={'email': f'ana@{d}', 'password': PASSWORD}).status_code for d in ('a.example.com', 'b.example.com')}
    assert names == {200}


def test_login_returns_short_access_token_and_refresh(client, make_user):
    make_user('ana@example.com')
    r = client.post('/api/auth/login', json={'email': 'ana@example.com', 'password': PASSWORD})
    assert r.status_code == 200
    body = r.json()
    assert body['token_type'] == 'bearer' and body['expires_in'] == settings.access_minutes * 60
    assert body['access_token'] != body['refresh_token']


def test_login_failures_share_one_generic_message(client, make_user):
    make_user('ana@example.com')
    wrong = client.post('/api/auth/login', json={'email': 'ana@example.com', 'password': 'incorrecta1'})
    unknown = client.post('/api/auth/login', json={'email': 'nadie@example.com', 'password': 'incorrecta1'})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()  # no revela si el correo existe


def test_login_is_rate_limited(client, make_user, monkeypatch):
    make_user('ana@example.com')
    monkeypatch.setattr(settings, 'login_max_attempts', 3)
    for _ in range(3):
        assert client.post('/api/auth/login', json={'email': 'ana@example.com', 'password': 'mala-clave1'}).status_code == 401
    blocked = client.post('/api/auth/login', json={'email': 'ana@example.com', 'password': PASSWORD})
    assert blocked.status_code == 429


def test_protected_endpoint_needs_a_valid_token(client, student):
    assert client.get('/api/auth/me').status_code == 401
    assert client.get('/api/auth/me', headers={'Authorization': 'Bearer esto-no-es-un-jwt'}).status_code == 401
    assert client.get('/api/auth/me', headers=student.headers).status_code == 200


def test_expired_token_is_rejected_with_its_own_message(client, student):
    payload = {'sub': str(student.id), 'type': 'access', 'iat': datetime.now(timezone.utc) - timedelta(hours=1),
               'exp': datetime.now(timezone.utc) - timedelta(minutes=1)}
    token = jwt.encode(payload, settings.jwt_secret, algorithm='HS256')
    r = client.get('/api/auth/me', headers={'Authorization': f'Bearer {token}'})
    assert r.status_code == 401 and 'venció' in r.json()['detail']


def test_refresh_token_cannot_be_used_as_access_token(client, student):
    r = client.get('/api/auth/me', headers={'Authorization': f'Bearer {student.refresh}'})
    assert r.status_code == 401


def test_token_with_wrong_type_or_wrong_signature_is_rejected(client, student):
    now = datetime.now(timezone.utc)
    wrong_type = jwt.encode({'sub': str(student.id), 'type': 'refresh', 'exp': now + timedelta(minutes=5)},
                            settings.jwt_secret, algorithm='HS256')
    wrong_key = jwt.encode({'sub': str(student.id), 'type': 'access', 'exp': now + timedelta(minutes=5)},
                           'otra-clave-de-32-bytes-o-mas-0123456789', algorithm='HS256')
    for token in (wrong_type, wrong_key):
        assert client.get('/api/auth/me', headers={'Authorization': f'Bearer {token}'}).status_code == 401


def test_refresh_rotates_and_old_token_stops_working(client, student):
    first = student.refresh
    r = client.post('/api/auth/refresh', json={'refresh_token': first})
    assert r.status_code == 200
    second = r.json()['refresh_token']
    assert second != first
    assert client.post('/api/auth/refresh', json={'refresh_token': first}).status_code == 401  # reutilizado
    assert client.post('/api/auth/refresh', json={'refresh_token': second}).status_code == 200


def test_logout_revokes_the_session(client, student):
    assert client.post('/api/auth/logout', json={'refresh_token': student.refresh}).status_code == 204
    assert client.post('/api/auth/refresh', json={'refresh_token': student.refresh}).status_code == 401
    assert client.post('/api/auth/logout', json={'refresh_token': student.refresh}).status_code == 204  # idempotente


def test_only_the_hash_of_the_refresh_token_is_stored(client, student):
    with database.SessionLocal() as db:
        stored = db.scalars(select(RefreshToken)).all()
    assert stored and all(student.refresh != t.token_hash and len(t.token_hash) == 64 for t in stored)


def test_remember_me_extends_only_the_refresh_token(client, make_user):
    make_user('ana@example.com')
    for remember, days in ((False, settings.refresh_days), (True, settings.refresh_days_remember)):
        body = client.post('/api/auth/login', json={'email': 'ana@example.com', 'password': PASSWORD, 'remember_me': remember}).json()
        assert body['expires_in'] == settings.access_minutes * 60       # el access token no cambia
        with database.SessionLocal() as db:
            record = db.scalars(select(RefreshToken).order_by(RefreshToken.id.desc())).first()
        left = (record.expires_at - datetime.now(timezone.utc).replace(tzinfo=None)).total_seconds() / 86400
        assert abs(left - days) < 0.001   # margen de un minuto: MySQL redondea los segundos fraccionarios


def test_dominio_institucional(client, monkeypatch):
    monkeypatch.setenv('ALLOWED_EMAIL_DOMAIN', 'yachaytech.edu.ec')
    malo = client.post('/api/auth/register', json={'email': 'ana@gmail.com', 'full_name': 'Ana Uno', 'password': PASSWORD})
    assert malo.status_code == 422
    bueno = client.post('/api/auth/register', json={'email': 'Ana@YachayTech.edu.ec', 'full_name': 'Ana Uno', 'password': PASSWORD})
    assert bueno.status_code == 201
