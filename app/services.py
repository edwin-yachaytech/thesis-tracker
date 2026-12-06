"""Reglas del dominio: proyectos, invitaciones, hitos, entregas y revisiones.

Los permisos dependen de la relación del usuario con el proyecto (estudiante o tutor),
no de un rol global. Cada función valida, cambia y confirma en una sola transacción.
"""
from datetime import date, timedelta
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.models import (
    InvitationStatus, Milestone, MilestoneStatus, MilestoneTemplate, Project, ProjectStatus, Review,
    ReviewDecision, Stage, Submission, SupervisionInvitation, User, utcnow,
)
from app.security import hash_token, new_opaque_token


def err(status: int, detail: str) -> HTTPException:
    return HTTPException(status_code=status, detail=detail)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def today() -> date:
    return utcnow().date()


# ------------------------------------------------------------------ carga y permisos
def _project_query():
    # populate_existing: la sesión no usa expire_on_commit, así que hay que refrescar lo ya cargado
    return select(Project).execution_options(populate_existing=True).options(
        selectinload(Project.student),
        selectinload(Project.supervisor),
        selectinload(Project.invitations),
        selectinload(Project.milestones).selectinload(Milestone.submissions).selectinload(Submission.reviews)
        .selectinload(Review.reviewer),
        selectinload(Project.milestones).selectinload(Milestone.submissions).selectinload(Submission.submitted_by),
    )


def get_project(db: Session, project_id: int) -> Project:
    project = db.scalar(_project_query().where(Project.id == project_id))
    if project is None:
        raise err(404, 'El proyecto no existe.')
    return project


def get_milestone(db: Session, milestone_id: int) -> Milestone:
    milestone = db.get(Milestone, milestone_id)
    if milestone is None:
        raise err(404, 'El hito no existe.')
    return milestone


def load_milestone(db: Session, milestone_id: int) -> Milestone:
    """Hito con su historial de entregas y revisiones, leído de nuevo desde la base."""
    milestone = db.scalar(
        select(Milestone).where(Milestone.id == milestone_id).execution_options(populate_existing=True).options(
            selectinload(Milestone.submissions).selectinload(Submission.reviews).selectinload(Review.reviewer),
            selectinload(Milestone.submissions).selectinload(Submission.submitted_by)))
    if milestone is None:
        raise err(404, 'El hito no existe.')
    return milestone


def role_in(project: Project, user: User) -> Optional[str]:
    if project.student_id == user.id:
        return 'student'
    if project.supervisor_id == user.id:
        return 'supervisor'
    return None


def require_member(project: Project, user: User) -> str:
    role = role_in(project, user)
    if role is None:
        raise err(403, 'No tienes acceso a este proyecto.')
    return role


def require_student(project: Project, user: User) -> None:
    if project.student_id != user.id:
        raise err(403, 'Solo el estudiante del proyecto puede hacer esto.')


def require_supervisor(project: Project, user: User) -> None:
    if project.supervisor_id != user.id:
        raise err(403, 'Solo el tutor del proyecto puede hacer esto.')


def my_open_project(db: Session, user: User) -> Optional[Project]:
    project_id = db.scalar(
        select(Project.id).where(Project.student_id == user.id, Project.status != ProjectStatus.archived)
        .order_by(Project.id.desc()))
    return get_project(db, project_id) if project_id else None


# ------------------------------------------------------------------ cálculo
def is_overdue(milestone: Milestone, on: Optional[date] = None) -> bool:
    on = on or today()
    return milestone.status != MilestoneStatus.approved and milestone.due_date is not None and milestone.due_date < on


def progress_of(milestones: list[Milestone]) -> dict:
    total = len(milestones)
    approved = sum(1 for m in milestones if m.status == MilestoneStatus.approved)
    overdue = sum(1 for m in milestones if is_overdue(m))
    return {'total': total, 'approved': approved, 'overdue': overdue,
            'pct': round(100 * approved / total, 1) if total else 0.0}


def can_advance_stage(project: Project) -> bool:
    if project.status != ProjectStatus.active or project.current_stage != Stage.T1:
        return False
    stage_one = [m for m in project.milestones if m.stage == Stage.T1]
    return bool(stage_one) and all(m.status == MilestoneStatus.approved for m in stage_one)


# ------------------------------------------------------------------ proyectos
def create_project(db: Session, user: User, title: str, description: Optional[str]) -> Project:
    if my_open_project(db, user) is not None:
        raise err(409, 'Ya tienes un proyecto abierto. Archívalo para crear otro.')
    project = Project(student_id=user.id, title=title, description=description)
    db.add(project)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise err(409, 'Ya tienes un proyecto abierto. Archívalo para crear otro.')
    return get_project(db, project.id)


def archive_project(db: Session, project: Project, user: User) -> Project:
    require_student(project, user)
    if project.status == ProjectStatus.archived:
        raise err(409, 'El proyecto ya está archivado.')
    now = utcnow()
    for inv in project.invitations:
        if inv.status == InvitationStatus.pending:
            inv.status = InvitationStatus.cancelled
    project.status = ProjectStatus.archived
    project.updated_at = now
    db.commit()
    return get_project(db, project.id)


def advance_stage(db: Session, project: Project, user: User) -> Project:
    require_supervisor(project, user)
    if project.status != ProjectStatus.active:
        raise err(409, 'El proyecto no está activo.')
    if project.current_stage != Stage.T1:
        raise err(409, 'El proyecto ya está en Titulación 2.')
    if not can_advance_stage(project):
        raise err(409, 'Todos los hitos de Titulación 1 deben estar aprobados para pasar a Titulación 2.')
    project.current_stage = Stage.T2
    project.stage_changed_at = utcnow()
    db.commit()
    return get_project(db, project.id)


# ------------------------------------------------------------------ invitaciones
def expire_stale(db: Session, invitations) -> None:
    now = utcnow()
    changed = False
    for inv in invitations:
        if inv.status == InvitationStatus.pending and inv.expires_at <= now:
            inv.status = InvitationStatus.expired
            changed = True
    if changed:
        db.commit()


def create_invitation(db: Session, project: Project, user: User, email: str, message: Optional[str]):
    """Devuelve (invitación, token en claro). El token no se guarda: solo su hash."""
    require_student(project, user)
    if project.status != ProjectStatus.awaiting_supervisor:
        raise err(409, 'Este proyecto ya tiene tutor o no está abierto.')
    expire_stale(db, project.invitations)
    invited = normalize_email(email)
    if invited == normalize_email(user.email):
        raise err(400, 'No puedes invitarte a ti mismo como tutor.')
    since = utcnow() - timedelta(days=1)
    recent = sum(1 for i in project.invitations if i.created_at >= since)
    if recent >= settings.invitations_per_day:
        raise err(429, 'Alcanzaste el máximo de invitaciones por día. Inténtalo mañana.')
    if any(i.status == InvitationStatus.pending for i in project.invitations):
        raise err(409, 'Ya hay una invitación pendiente. Cancélala antes de enviar otra.')
    token = new_opaque_token()
    inv = SupervisionInvitation(
        project_id=project.id, invited_by_id=user.id, invited_email=invited, token_hash=hash_token(token),
        message=message, expires_at=utcnow() + timedelta(days=settings.invitation_days))
    db.add(inv)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise err(409, 'Ya hay una invitación pendiente. Cancélala antes de enviar otra.')
    return inv, token


def invitation_url(token: str) -> str:
    return f'{settings.public_url}/#/invitaciones/{token}'


def cancel_invitation(db: Session, project: Project, invitation_id: int, user: User) -> SupervisionInvitation:
    require_student(project, user)
    inv = next((i for i in project.invitations if i.id == invitation_id), None)
    if inv is None:
        raise err(404, 'La invitación no existe.')
    if inv.status != InvitationStatus.pending:
        raise err(409, 'Solo se pueden cancelar invitaciones pendientes.')
    inv.status = InvitationStatus.cancelled
    db.commit()
    return inv


def get_invitation_by_token(db: Session, token: str) -> SupervisionInvitation:
    inv = db.scalar(
        select(SupervisionInvitation).where(SupervisionInvitation.token_hash == hash_token(token))
        .options(selectinload(SupervisionInvitation.project).selectinload(Project.student)))
    if inv is None:
        raise err(404, 'La invitación no existe o el enlace es incorrecto.')
    expire_stale(db, [inv])
    return inv


def _check_answerable(inv: SupervisionInvitation, user: User) -> None:
    if inv.status == InvitationStatus.expired:
        raise err(410, 'La invitación venció. Pide al estudiante que envíe una nueva.')
    if inv.status != InvitationStatus.pending:
        raise err(409, 'Esta invitación ya no está pendiente.')
    if inv.project.student_id == user.id:
        raise err(403, 'No puedes responder tu propia invitación.')
    if normalize_email(user.email) != inv.invited_email:
        raise err(403, f'Esta invitación es para {inv.invited_email}. Inicia sesión con ese correo.')


def accept_invitation(db: Session, inv: SupervisionInvitation, user: User) -> Project:
    _check_answerable(inv, user)
    project = get_project(db, inv.project_id)
    if project.status != ProjectStatus.awaiting_supervisor:
        raise err(409, 'El proyecto ya no está esperando tutor.')
    now = utcnow()
    inv.status = InvitationStatus.accepted
    inv.responded_at = now
    inv.responded_by_id = user.id
    project.supervisor_id = user.id
    project.status = ProjectStatus.active
    project.supervisor_accepted_at = now
    if not project.milestones:
        for template in db.scalars(select(MilestoneTemplate).order_by(MilestoneTemplate.stage, MilestoneTemplate.position)):
            db.add(Milestone(project_id=project.id, template_id=template.id, stage=template.stage,
                             position=template.position, title=template.title, description=template.description))
    db.commit()
    return get_project(db, project.id)


def decline_invitation(db: Session, inv: SupervisionInvitation, user: User) -> None:
    _check_answerable(inv, user)
    inv.status = InvitationStatus.declined
    inv.responded_at = utcnow()
    inv.responded_by_id = user.id
    db.commit()


# ------------------------------------------------------------------ hitos
def _require_active(project: Project) -> None:
    if project.status != ProjectStatus.active:
        raise err(409, 'El proyecto no está activo.')


def create_milestone(db: Session, project: Project, user: User, stage: Stage, title: str,
                     description: Optional[str], due_date: Optional[date]) -> Milestone:
    require_supervisor(project, user)
    _require_active(project)
    position = max((m.position for m in project.milestones if m.stage == stage), default=0) + 1
    milestone = Milestone(project_id=project.id, stage=stage, position=position, title=title,
                          description=description, due_date=due_date)
    db.add(milestone)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise err(409, 'No se pudo crear el hito. Inténtalo de nuevo.')
    return load_milestone(db, milestone.id)


def update_milestone(db: Session, milestone: Milestone, user: User, data) -> Milestone:
    project = get_project(db, milestone.project_id)
    require_supervisor(project, user)
    _require_active(project)
    if data.title is not None:
        milestone.title = ' '.join(data.title.split())
    if data.description is not None:
        milestone.description = data.description.strip() or None
    if data.clear_due_date:
        milestone.due_date = None
    elif data.due_date is not None:
        milestone.due_date = data.due_date
    db.commit()
    return load_milestone(db, milestone.id)


def delete_milestone(db: Session, milestone: Milestone, user: User) -> None:
    project = get_project(db, milestone.project_id)
    require_supervisor(project, user)
    _require_active(project)
    if milestone.submissions:
        raise err(409, 'El hito ya tiene entregas y no se puede eliminar.')
    db.delete(milestone)
    db.commit()


# ------------------------------------------------------------------ entregas y revisiones
def submit(db: Session, milestone: Milestone, user: User, url: str, note: Optional[str]) -> Milestone:
    project = get_project(db, milestone.project_id)
    require_student(project, user)
    _require_active(project)
    if milestone.stage != project.current_stage:
        raise err(409, 'Este hito pertenece a una etapa que todavía no empieza.')
    if milestone.status == MilestoneStatus.submitted:
        raise err(409, 'El hito está esperando la revisión del tutor.')
    if milestone.status == MilestoneStatus.approved:
        raise err(409, 'El hito ya fue aprobado.')
    version = max((s.version for s in milestone.submissions), default=0) + 1
    db.add(Submission(milestone_id=milestone.id, submitted_by_id=user.id, version=version, url=url, note=note))
    milestone.status = MilestoneStatus.submitted
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise err(409, 'La entrega coincidió con otra. Inténtalo de nuevo.')
    return load_milestone(db, milestone.id)


def review(db: Session, submission: Submission, user: User, decision: ReviewDecision,
           comment: Optional[str]) -> Milestone:
    milestone = submission.milestone
    project = get_project(db, milestone.project_id)
    require_supervisor(project, user)
    _require_active(project)
    if decision != ReviewDecision.approved and not comment:
        raise err(422, 'Escribe un comentario para el estudiante.')
    if decision in (ReviewDecision.approved, ReviewDecision.changes_requested):
        if milestone.status != MilestoneStatus.submitted:
            raise err(409, 'El hito no está esperando revisión.')
        if submission.version != max(s.version for s in milestone.submissions):
            raise err(409, 'Esta no es la última versión entregada.')
    db.add(Review(submission_id=submission.id, reviewer_id=user.id, decision=decision, comment=comment))
    if decision == ReviewDecision.approved:
        milestone.status = MilestoneStatus.approved
        milestone.approved_at = utcnow()
        last_stage = [m for m in project.milestones if m.stage == Stage.T2]
        if project.current_stage == Stage.T2 and last_stage and all(
                m.status == MilestoneStatus.approved for m in last_stage):
            project.status = ProjectStatus.completed
            project.completed_at = utcnow()
    elif decision == ReviewDecision.changes_requested:
        milestone.status = MilestoneStatus.changes_requested
    db.commit()
    return load_milestone(db, milestone.id)


# ------------------------------------------------------------------ panel del tutor
def supervised_projects(db: Session, user: User) -> list[Project]:
    return list(db.scalars(
        _project_query().where(Project.supervisor_id == user.id,
                               Project.status.in_([ProjectStatus.active, ProjectStatus.completed]))
        .order_by(Project.id)).unique())


def supervised_count(db: Session, user: User) -> int:
    return db.scalar(select(func.count(Project.id)).where(
        Project.supervisor_id == user.id,
        Project.status.in_([ProjectStatus.active, ProjectStatus.completed]))) or 0
