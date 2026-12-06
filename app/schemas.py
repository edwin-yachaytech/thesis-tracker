"""Esquemas de entrada y salida de la API (Pydantic)."""
from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.config import check_institutional_email
from app.models import InvitationStatus, MilestoneStatus, ProjectStatus, ReviewDecision, Stage
from app.security import MAX_PASSWORD_BYTES


def _clean(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = value.strip()
    return value or None


# ------------------------------------------------------------------ entrada
class RegisterIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120, description='Nombre y apellido')
    password: str = Field(min_length=8, description='Mínimo 8 caracteres; máximo 72 bytes')

    @field_validator('email')
    @classmethod
    def _domain(cls, v):
        return check_institutional_email(v)

    @field_validator('full_name')
    @classmethod
    def _name(cls, v: str) -> str:
        return ' '.join(v.split())

    @field_validator('password')
    @classmethod
    def _password(cls, v: str) -> str:
        if len(v.encode('utf-8')) > MAX_PASSWORD_BYTES:
            raise ValueError('La contraseña no puede superar 72 bytes')
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)
    remember_me: bool = False


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=10, max_length=300)


class ProjectCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)

    @field_validator('title')
    @classmethod
    def _title(cls, v: str) -> str:
        return ' '.join(v.split())

    @field_validator('description')
    @classmethod
    def _desc(cls, v):
        return _clean(v)


class InvitationCreate(BaseModel):
    email: EmailStr
    message: Optional[str] = Field(default=None, max_length=1000)

    @field_validator('email')
    @classmethod
    def _domain(cls, v):
        return check_institutional_email(v)

    @field_validator('message')
    @classmethod
    def _msg(cls, v):
        return _clean(v)


class MilestoneCreate(BaseModel):
    stage: Stage
    title: str = Field(min_length=3, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    due_date: Optional[date] = None

    @field_validator('title')
    @classmethod
    def _title(cls, v: str) -> str:
        return ' '.join(v.split())

    @field_validator('description')
    @classmethod
    def _desc(cls, v):
        return _clean(v)


class MilestoneUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    due_date: Optional[date] = None
    clear_due_date: bool = False


class SubmissionCreate(BaseModel):
    url: str = Field(min_length=8, max_length=500, description='Enlace http o https al documento')
    note: Optional[str] = Field(default=None, max_length=2000)

    @field_validator('url')
    @classmethod
    def _url(cls, v: str) -> str:
        v = v.strip()
        if not (v.lower().startswith('http://') or v.lower().startswith('https://')) or ' ' in v:
            raise ValueError('El enlace debe empezar con http:// o https://')
        return v

    @field_validator('note')
    @classmethod
    def _note(cls, v):
        return _clean(v)


class ReviewCreate(BaseModel):
    decision: ReviewDecision
    comment: Optional[str] = Field(default=None, max_length=5000)

    @field_validator('comment')
    @classmethod
    def _comment(cls, v):
        return _clean(v)


# ------------------------------------------------------------------ salida
class UserBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    username: str
    full_name: str


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal['bearer'] = 'bearer'
    expires_in: int = Field(description='Segundos de vida del access token')


class MeOut(BaseModel):
    user: UserOut
    has_open_project: bool
    supervised_count: int


class ReviewOut(BaseModel):
    id: int
    decision: ReviewDecision
    comment: Optional[str]
    created_at: datetime
    reviewer: UserBrief


class SubmissionOut(BaseModel):
    id: int
    version: int
    url: str
    note: Optional[str]
    submitted_at: datetime
    submitted_by: UserBrief
    reviews: list[ReviewOut]


class MilestoneOut(BaseModel):
    id: int
    project_id: int
    stage: Stage
    position: int
    title: str
    description: Optional[str]
    due_date: Optional[date]
    status: MilestoneStatus
    approved_at: Optional[datetime]
    is_overdue: bool
    latest_version: Optional[int]
    submissions: list[SubmissionOut]


class InvitationOut(BaseModel):
    id: int
    invited_email: str
    status: InvitationStatus
    message: Optional[str]
    expires_at: datetime
    created_at: datetime
    responded_at: Optional[datetime]


class ProgressOut(BaseModel):
    total: int
    approved: int
    overdue: int
    pct: float


class ProjectOut(BaseModel):
    id: int
    title: str
    description: Optional[str]
    status: ProjectStatus
    current_stage: Stage
    my_role: Literal['student', 'supervisor']
    student: UserBrief
    supervisor: Optional[UserBrief]
    invitation: Optional[InvitationOut]
    progress: ProgressOut
    can_advance_stage: bool
    milestones: list[MilestoneOut]
    created_at: datetime


class InvitationCreatedOut(BaseModel):
    invitation: InvitationOut
    invite_url: str = Field(description='Enlace para copiar y enviar por otro medio si el correo falla')
    email_sent: bool
    email_error: Optional[str]


class InvitationInfoOut(BaseModel):
    status: InvitationStatus
    project_title: str
    student_name: str
    message: Optional[str]
    invited_email: str
    expires_at: datetime
    email_matches: bool = Field(description='El correo de tu cuenta coincide con el de la invitación')
    is_own_project: bool


class SupervisedItem(BaseModel):
    project_id: int
    title: str
    student: UserBrief
    status: ProjectStatus
    current_stage: Stage
    progress: ProgressOut
    pending_reviews: int
    next_due: Optional[date]


class ReviewQueueItem(BaseModel):
    project_id: int
    project_title: str
    student_name: str
    milestone_id: int
    milestone_title: str
    version: int
    submitted_at: datetime


class DashboardOut(BaseModel):
    projects: list[SupervisedItem]
    review_queue: list[ReviewQueueItem]


class Message(BaseModel):
    detail: str
