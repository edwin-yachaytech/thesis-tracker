"""Proyectos del estudiante e invitaciones al tutor."""
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import emailer, schemas, serializers, services
from app.database import get_db
from app.deps import get_current_user
from app.models import User

router = APIRouter(prefix='/projects', tags=['Proyectos'])


@router.post('', response_model=schemas.ProjectOut, status_code=201, summary='Crear mi proyecto de titulación')
def create_project(data: schemas.ProjectCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = services.create_project(db, user, data.title, data.description)
    return serializers.project_out(project, user)


@router.get('/mine', response_model=Optional[schemas.ProjectOut], summary='Mi proyecto abierto (o null)')
def my_project(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = services.my_open_project(db, user)
    if project is None:
        return None
    services.expire_stale(db, project.invitations)
    return serializers.project_out(project, user)


@router.get('/{project_id}', response_model=schemas.ProjectOut, summary='Ver un proyecto (estudiante o tutor)')
def get_project(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = services.get_project(db, project_id)
    services.require_member(project, user)
    services.expire_stale(db, project.invitations)
    return serializers.project_out(project, user)


@router.post('/{project_id}/archive', response_model=schemas.ProjectOut, summary='Archivar el proyecto')
def archive(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = services.get_project(db, project_id)
    return serializers.project_out(services.archive_project(db, project, user), user)


@router.post('/{project_id}/advance-stage', response_model=schemas.ProjectOut,
             summary='Pasar de Titulación 1 a Titulación 2 (tutor)')
def advance_stage(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = services.get_project(db, project_id)
    return serializers.project_out(services.advance_stage(db, project, user), user)


@router.post('/{project_id}/invitations', response_model=schemas.InvitationCreatedOut, status_code=201,
             summary='Invitar a un tutor por correo (estudiante)')
def invite(project_id: int, data: schemas.InvitationCreate, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    project = services.get_project(db, project_id)
    inv, token = services.create_invitation(db, project, user, data.email, data.message)
    url = services.invitation_url(token)
    sent, error = True, None
    try:
        emailer.send(emailer.build_invitation_email(inv.invited_email, user.full_name, project.title, inv.message, url))
    except Exception as exc:  # un fallo del proveedor no debe perder la invitación
        sent, error = False, 'No se pudo enviar el correo. Copia el enlace y envíalo por otro medio.'
        emailer.log.error('Fallo al enviar la invitación %s: %s', inv.id, exc)
    return schemas.InvitationCreatedOut(invitation=serializers.invitation_out(inv), invite_url=url,
                                        email_sent=sent, email_error=error)


@router.post('/{project_id}/invitations/{invitation_id}/cancel', response_model=schemas.InvitationOut,
             summary='Cancelar una invitación pendiente (estudiante)')
def cancel_invitation(project_id: int, invitation_id: int, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    project = services.get_project(db, project_id)
    return serializers.invitation_out(services.cancel_invitation(db, project, invitation_id, user))


@router.post('/{project_id}/milestones', response_model=schemas.MilestoneOut, status_code=201,
             summary='Agregar un hito (tutor)')
def create_milestone(project_id: int, data: schemas.MilestoneCreate, user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    project = services.get_project(db, project_id)
    milestone = services.create_milestone(db, project, user, data.stage, data.title, data.description, data.due_date)
    return serializers.milestone_out(milestone)
