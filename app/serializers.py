"""Convierte los objetos del ORM en las respuestas de la API."""
from typing import Optional

from app import schemas
from app.models import InvitationStatus, Milestone, Project, Review, Submission, User
from app.services import can_advance_stage, is_overdue, progress_of, role_in


def user_brief(user: Optional[User]) -> Optional[schemas.UserBrief]:
    return schemas.UserBrief.model_validate(user) if user else None


def review_out(review: Review) -> schemas.ReviewOut:
    return schemas.ReviewOut(id=review.id, decision=review.decision, comment=review.comment,
                             created_at=review.created_at, reviewer=user_brief(review.reviewer))


def submission_out(submission: Submission) -> schemas.SubmissionOut:
    return schemas.SubmissionOut(
        id=submission.id, version=submission.version, url=submission.url, note=submission.note,
        submitted_at=submission.submitted_at, submitted_by=user_brief(submission.submitted_by),
        reviews=[review_out(r) for r in submission.reviews])


def milestone_out(milestone: Milestone) -> schemas.MilestoneOut:
    versions = [s.version for s in milestone.submissions]
    return schemas.MilestoneOut(
        id=milestone.id, project_id=milestone.project_id, stage=milestone.stage, position=milestone.position,
        title=milestone.title, description=milestone.description, due_date=milestone.due_date,
        status=milestone.status, approved_at=milestone.approved_at, is_overdue=is_overdue(milestone),
        latest_version=max(versions) if versions else None,
        submissions=[submission_out(s) for s in milestone.submissions])


def invitation_out(inv) -> schemas.InvitationOut:
    return schemas.InvitationOut(
        id=inv.id, invited_email=inv.invited_email, status=inv.status, message=inv.message,
        expires_at=inv.expires_at, created_at=inv.created_at, responded_at=inv.responded_at)


def _visible_invitation(project: Project):
    """Muestra la pendiente; si no hay, la última (rechazada, vencida o cancelada)."""
    pending = [i for i in project.invitations if i.status == InvitationStatus.pending]
    if pending:
        return pending[-1]
    answered = [i for i in project.invitations if i.status != InvitationStatus.accepted]
    return answered[-1] if answered else None


def project_out(project: Project, user: User) -> schemas.ProjectOut:
    role = role_in(project, user)
    invitation = _visible_invitation(project) if role == 'student' else None
    return schemas.ProjectOut(
        id=project.id, title=project.title, description=project.description, status=project.status,
        current_stage=project.current_stage, my_role=role, student=user_brief(project.student),
        supervisor=user_brief(project.supervisor),
        invitation=invitation_out(invitation) if invitation else None,
        progress=schemas.ProgressOut(**progress_of(project.milestones)),
        can_advance_stage=can_advance_stage(project) and role == 'supervisor',
        milestones=[milestone_out(m) for m in project.milestones], created_at=project.created_at)
