"""Panel del tutor: avance de sus estudiantes y cola de revisiones."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import schemas, serializers, services
from app.database import get_db
from app.deps import get_current_user
from app.models import MilestoneStatus, User

router = APIRouter(prefix='/dashboard', tags=['Panel'])


@router.get('/supervisor', response_model=schemas.DashboardOut, summary='Estudiantes que superviso y entregas por revisar')
def supervisor_dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items, queue = [], []
    for project in services.supervised_projects(db, user):
        progress = schemas.ProgressOut(**services.progress_of(project.milestones))
        waiting = [m for m in project.milestones if m.status == MilestoneStatus.submitted]
        due = [m.due_date for m in project.milestones if m.status != MilestoneStatus.approved and m.due_date]
        items.append(schemas.SupervisedItem(
            project_id=project.id, title=project.title, student=serializers.user_brief(project.student),
            status=project.status, current_stage=project.current_stage, progress=progress,
            pending_reviews=len(waiting), next_due=min(due) if due else None))
        for milestone in waiting:
            latest = max(milestone.submissions, key=lambda s: s.version)
            queue.append(schemas.ReviewQueueItem(
                project_id=project.id, project_title=project.title, student_name=project.student.full_name,
                milestone_id=milestone.id, milestone_title=milestone.title, version=latest.version,
                submitted_at=latest.submitted_at))
    items.sort(key=lambda i: (-i.progress.overdue, -i.pending_reviews, i.progress.pct))
    queue.sort(key=lambda q: q.submitted_at)
    return schemas.DashboardOut(projects=items, review_queue=queue)
