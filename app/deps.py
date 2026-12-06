"""Dependencias de FastAPI: usuario autenticado a partir del access token."""
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False, description='Access token JWT obtenido en /api/auth/login')


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={'WWW-Authenticate': 'Bearer'})


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise _unauthorized('Falta el token de acceso.')
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise _unauthorized('El token de acceso venció.')
    except jwt.InvalidTokenError:
        raise _unauthorized('Token de acceso inválido.')
    user = db.get(User, int(payload['sub']))
    if user is None or not user.is_active:
        raise _unauthorized('La cuenta no existe o está desactivada.')
    return user
