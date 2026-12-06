"""Respuesta del tutor a la invitación que recibió por correo."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import schemas, serializers, services
from app.database import get_db
from app.deps import get_current_user
from app.models import User

router = APIRouter(prefix='/invitations', tags=['Invitaciones'])


@router.get('/{token}', response_model=schemas.InvitationInfoOut, summary='Ver los datos de una invitación')
def info(token: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    inv = services.get_invitation_by_token(db, token)
    return schemas.InvitationInfoOut(
        status=inv.status, project_title=inv.project.title, student_name=inv.project.student.full_name,
        message=inv.message, invited_email=inv.invited_email, expires_at=inv.expires_at,
        email_matches=services.normalize_email(user.email) == inv.invited_email,
        is_own_project=inv.project.student_id == user.id)


@router.post('/{token}/accept', response_model=schemas.ProjectOut,
             summary='Aceptar ser tutor (queda fijo para Titulación 1 y 2)')
def accept(token: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    inv = services.get_invitation_by_token(db, token)
    return serializers.project_out(services.accept_invitation(db, inv, user), user)


@router.post('/{token}/decline', response_model=schemas.Message, summary='Rechazar la invitación')
def decline(token: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    inv = services.get_invitation_by_token(db, token)
    services.decline_invitation(db, inv, user)
    return schemas.Message(detail='Rechazaste la invitación. El estudiante podrá invitar a otro tutor.')
