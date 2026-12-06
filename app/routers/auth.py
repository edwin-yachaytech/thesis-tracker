"""Registro, inicio de sesión, refresh con rotación y cierre de sesión."""
import re
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import schemas, services
from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.models import RefreshToken, User, utcnow
from app.security import (
    create_access_token, hash_password, hash_token, login_limiter, new_opaque_token, verify_password,
)

router = APIRouter(prefix='/auth', tags=['Autenticación'])

# Se verifica contra este hash cuando el correo no existe, para que el tiempo de respuesta no lo delate.
_DUMMY_HASH = hash_password('contraseña-de-relleno')


def _issue_tokens(db: Session, user: User, remember_me: bool) -> schemas.TokenOut:
    raw = new_opaque_token()
    days = settings.refresh_days_remember if remember_me else settings.refresh_days
    db.add(RefreshToken(user_id=user.id, token_hash=hash_token(raw), remember_me=remember_me,
                        expires_at=utcnow() + timedelta(days=days)))
    db.commit()
    return schemas.TokenOut(access_token=create_access_token(user.id), refresh_token=raw,
                            expires_in=settings.access_minutes * 60)


def _unique_username(db: Session, email: str) -> str:
    base = re.sub(r'[^a-z0-9]', '', email.split('@')[0].lower())[:20] or 'usuario'
    candidate = base
    for n in range(2, 60):
        if db.scalar(select(User.id).where(User.username == candidate)) is None:
            return candidate
        candidate = f'{base}{n}'
    return f'{base}{secrets.token_hex(3)}'


@router.post('/register', response_model=schemas.UserOut, status_code=201, summary='Crear una cuenta')
def register(data: schemas.RegisterIn, db: Session = Depends(get_db)):
    email = services.normalize_email(data.email)
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise services.err(409, 'Ya existe una cuenta con ese correo.')
    user = User(email=email, username=_unique_username(db, email), full_name=data.full_name,
                password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise services.err(409, 'Ya existe una cuenta con ese correo.')
    return user


@router.post('/login', response_model=schemas.TokenOut, summary='Iniciar sesión')
def login(data: schemas.LoginIn, request: Request, db: Session = Depends(get_db)):
    email = services.normalize_email(data.email)
    key = f'{request.client.host if request.client else "?"}|{email}'
    if login_limiter.blocked(key):
        raise services.err(429, 'Demasiados intentos fallidos. Espera unos minutos.')
    user = db.scalar(select(User).where(User.email == email))
    hashed = user.password_hash if user and user.password_hash else _DUMMY_HASH
    ok = verify_password(data.password, hashed) and user is not None and user.password_hash is not None
    if not ok or not user.is_active:
        login_limiter.record(key)
        raise services.err(401, 'Correo o contraseña incorrectos.')
    login_limiter.reset(key)
    return _issue_tokens(db, user, data.remember_me)


@router.post('/refresh', response_model=schemas.TokenOut, summary='Renovar la sesión (rotación)')
def refresh(data: schemas.RefreshIn, db: Session = Depends(get_db)):
    record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(data.refresh_token)))
    if record is None or record.revoked_at is not None or record.expires_at <= utcnow():
        raise services.err(401, 'La sesión no es válida o venció. Inicia sesión de nuevo.')
    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise services.err(401, 'La cuenta no existe o está desactivada.')
    record.revoked_at = utcnow()  # cada uso revoca el token y emite uno nuevo
    return _issue_tokens(db, user, record.remember_me)


@router.post('/logout', status_code=204, summary='Cerrar sesión (revoca el refresh token)')
def logout(data: schemas.RefreshIn, db: Session = Depends(get_db)):
    record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(data.refresh_token)))
    if record is not None and record.revoked_at is None:
        record.revoked_at = utcnow()
        db.commit()
    return Response(status_code=204)


@router.get('/me', response_model=schemas.MeOut, summary='Mi cuenta')
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return schemas.MeOut(user=user, has_open_project=services.my_open_project(db, user) is not None,
                         supervised_count=services.supervised_count(db, user))
