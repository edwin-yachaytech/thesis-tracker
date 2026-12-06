"""Hitos, entregas del estudiante y revisiones del tutor."""
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app import schemas, serializers, services
from app.database import get_db
from app.deps import get_current_user
from app.models import Submission, User

router = APIRouter(tags=['Hitos, entregas y revisiones'])


@router.get('/milestones/{milestone_id}', response_model=schemas.MilestoneOut, summary='Ver un hito con su historial')
def get_milestone(milestone_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    milestone = services.get_milestone(db, milestone_id)
    services.require_member(services.get_project(db, milestone.project_id), user)
    return serializers.milestone_out(milestone)


@router.patch('/milestones/{milestone_id}', response_model=schemas.MilestoneOut, summary='Editar un hito (tutor)')
def update_milestone(milestone_id: int, data: schemas.MilestoneUpdate, user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    milestone = services.get_milestone(db, milestone_id)
    return serializers.milestone_out(services.update_milestone(db, milestone, user, data))


@router.delete('/milestones/{milestone_id}', status_code=204, summary='Eliminar un hito sin entregas (tutor)')
def delete_milestone(milestone_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    services.delete_milestone(db, services.get_milestone(db, milestone_id), user)
    return Response(status_code=204)


@router.post('/milestones/{milestone_id}/submissions', response_model=schemas.MilestoneOut, status_code=201,
             summary='Registrar una entrega: un enlace a tu documento (estudiante)')
def submit(milestone_id: int, data: schemas.SubmissionCreate, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    milestone = services.get_milestone(db, milestone_id)
    return serializers.milestone_out(services.submit(db, milestone, user, data.url, data.note))


@router.post('/submissions/{submission_id}/reviews', response_model=schemas.MilestoneOut, status_code=201,
             summary='Comentar, aprobar o pedir cambios (tutor)')
def create_review(submission_id: int, data: schemas.ReviewCreate, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    submission = db.get(Submission, submission_id)
    if submission is None:
        raise services.err(404, 'La entrega no existe.')
    return serializers.milestone_out(services.review(db, submission, user, data.decision, data.comment))
