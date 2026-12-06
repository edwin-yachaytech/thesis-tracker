"""Contraseñas con bcrypt, access token JWT y refresh token opaco con rotación."""
import hashlib
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import settings

ALGORITHM = 'HS256'  # el algoritmo se fija en el servidor, nunca se lee del token
MAX_PASSWORD_BYTES = 72  # límite de bcrypt


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt(rounds=settings.bcrypt_rounds)).decode('ascii')


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('ascii'))
    except ValueError:
        return False


def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        'sub': str(user_id),
        'type': 'access',
        'iat': now,
        'exp': now + timedelta(minutes=settings.access_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Lanza jwt.ExpiredSignatureError o jwt.InvalidTokenError."""
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM], options={'require': ['exp', 'sub']})
    if payload.get('type') != 'access':
        raise jwt.InvalidTokenError('tipo de token incorrecto')
    return payload


def new_opaque_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    """Solo se guarda el SHA-256 de los tokens de refresco y de invitación."""
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


class RateLimiter:
    """Limita intentos fallidos por clave dentro de una ventana (en memoria, un solo proceso)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque] = defaultdict(deque)

    def _prune(self, key: str, now: float) -> deque:
        hits = self._hits[key]
        while hits and now - hits[0] > settings.login_window_seconds:
            hits.popleft()
        return hits

    def blocked(self, key: str) -> bool:
        return len(self._prune(key, time.monotonic())) >= settings.login_max_attempts

    def record(self, key: str) -> None:
        now = time.monotonic()
        self._prune(key, now).append(now)

    def reset(self, key: str | None = None) -> None:
        if key is None:
            self._hits.clear()
        else:
            self._hits.pop(key, None)


login_limiter = RateLimiter()
