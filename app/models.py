"""Modelos SQLAlchemy 2.0 del sistema de seguimiento de titulación.

Funcionan en MySQL 8.0.16 o superior (destino de producción) y en SQLite 3.31 o
superior (instalación de cero pasos para desarrollar y demostrar). No hay rol
global: ser estudiante o tutor depende del proyecto.
"""
import enum
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import (
    CHAR, BigInteger, Boolean, CheckConstraint, Computed, Date, DateTime, Enum, ForeignKey, Index,
    Integer, SmallInteger, String, Text, UniqueConstraint, text,
)
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    """Hora UTC sin zona horaria: así se guardan todas las fechas."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Las llaves foráneas hacia users no declaran ON DELETE: el valor por defecto (NO ACTION) ya impide borrar
# usuarios con datos, y TiDB rechaza un RESTRICT explícito sobre columnas usadas en un CHECK.
# En MySQL: enteros sin signo. En SQLite: INTEGER (único tipo que se autoincrementa como clave).
BigId = BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(Integer(), 'sqlite')
SmallId = SmallInteger().with_variant(mysql.SMALLINT(unsigned=True), 'mysql').with_variant(Integer(), 'sqlite')
UInt = Integer().with_variant(mysql.INTEGER(unsigned=True), 'mysql')
USmall = SmallInteger().with_variant(mysql.SMALLINT(unsigned=True), 'mysql')
NOW = text('CURRENT_TIMESTAMP')


class Base(DeclarativeBase):
    pass


def _enum(py_enum, name):
    """ENUM nativo en MySQL; texto en SQLite. Guarda el valor y no el nombre."""
    return Enum(py_enum, name=name, values_callable=lambda e: [m.value for m in e])


class AuthProvider(str, enum.Enum):
    local = 'local'
    github = 'github'


class Stage(str, enum.Enum):
    T1 = 'T1'
    T2 = 'T2'


class ProjectStatus(str, enum.Enum):
    awaiting_supervisor = 'awaiting_supervisor'
    active = 'active'
    completed = 'completed'
    archived = 'archived'


class InvitationStatus(str, enum.Enum):
    pending = 'pending'
    accepted = 'accepted'
    declined = 'declined'
    cancelled = 'cancelled'
    expired = 'expired'


class MilestoneStatus(str, enum.Enum):
    pending = 'pending'
    submitted = 'submitted'
    changes_requested = 'changes_requested'
    approved = 'approved'


class ReviewDecision(str, enum.Enum):
    comment = 'comment'
    approved = 'approved'
    changes_requested = 'changes_requested'


# ---------------------------------------------------------------------
class User(Base):
    __tablename__ = 'users'
    __table_args__ = (
        UniqueConstraint('email', name='uq_users_email'),
        UniqueConstraint('username', name='uq_users_username'),
        UniqueConstraint('auth_provider', 'provider_user_id', name='uq_users_provider'),
        CheckConstraint(
            "(auth_provider = 'local' AND password_hash IS NOT NULL AND provider_user_id IS NULL) "
            "OR (auth_provider <> 'local' AND password_hash IS NULL AND provider_user_id IS NOT NULL)",
            name='ck_users_auth'),
        {'mysql_engine': 'InnoDB'},
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255))
    username: Mapped[str] = mapped_column(String(50))
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[Optional[str]] = mapped_column(String(255))
    auth_provider: Mapped[AuthProvider] = mapped_column(
        _enum(AuthProvider, 'auth_provider'), default=AuthProvider.local, server_default='local')
    provider_user_id: Mapped[Optional[str]] = mapped_column(String(64))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text('1'))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, server_default=NOW)

    refresh_tokens: Mapped[list['RefreshToken']] = relationship(
        back_populates='user', cascade='all, delete-orphan', passive_deletes=True)


class RefreshToken(Base):
    __tablename__ = 'refresh_tokens'
    __table_args__ = (
        UniqueConstraint('token_hash', name='uq_refresh_token_hash'),
        Index('ix_refresh_user', 'user_id'),
        {'mysql_engine': 'InnoDB'},
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigId, ForeignKey('users.id', ondelete='CASCADE', name='fk_refresh_user'))
    token_hash: Mapped[str] = mapped_column(CHAR(64))  # SHA-256 en hexadecimal
    remember_me: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text('0'))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, server_default=NOW)

    user: Mapped[User] = relationship(back_populates='refresh_tokens')


class Project(Base):
    __tablename__ = 'projects'
    __table_args__ = (
        UniqueConstraint('open_student_id', name='uq_projects_one_open_per_student'),
        Index('ix_projects_student', 'student_id'),
        Index('ix_projects_supervisor', 'supervisor_id', 'status'),
        CheckConstraint(
            "(status = 'awaiting_supervisor' AND supervisor_id IS NULL) "
            "OR (status IN ('active', 'completed') AND supervisor_id IS NOT NULL) "
            "OR status = 'archived'",
            name='ck_projects_supervisor_status'),
        CheckConstraint('supervisor_id IS NULL OR supervisor_id <> student_id', name='ck_projects_not_self'),
        {'mysql_engine': 'InnoDB'},
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        BigId, ForeignKey('users.id', name='fk_projects_student'))
    supervisor_id: Mapped[Optional[int]] = mapped_column(
        BigId, ForeignKey('users.id', name='fk_projects_supervisor'))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[ProjectStatus] = mapped_column(
        _enum(ProjectStatus, 'project_status'), default=ProjectStatus.awaiting_supervisor,
        server_default='awaiting_supervisor')
    current_stage: Mapped[Stage] = mapped_column(_enum(Stage, 'stage'), default=Stage.T1, server_default='T1')
    supervisor_accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    stage_changed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, server_default=NOW)
    # Vale NULL si el proyecto está archivado: el índice único limita solo los abiertos.
    open_student_id: Mapped[Optional[int]] = mapped_column(
        BigId, Computed("CASE WHEN status = 'archived' THEN NULL ELSE student_id END", persisted=False))

    student: Mapped[User] = relationship(foreign_keys=[student_id])
    supervisor: Mapped[Optional[User]] = relationship(foreign_keys=[supervisor_id])
    invitations: Mapped[list['SupervisionInvitation']] = relationship(
        back_populates='project', cascade='all, delete-orphan', passive_deletes=True,
        order_by='SupervisionInvitation.id')
    milestones: Mapped[list['Milestone']] = relationship(
        back_populates='project', cascade='all, delete-orphan', passive_deletes=True,
        order_by='Milestone.stage, Milestone.position')


class SupervisionInvitation(Base):
    __tablename__ = 'supervision_invitations'
    __table_args__ = (
        UniqueConstraint('token_hash', name='uq_invitation_token'),
        UniqueConstraint('pending_project_id', name='uq_invitation_one_pending'),
        Index('ix_invitation_project', 'project_id'),
        Index('ix_invitation_email', 'invited_email', 'status'),
        CheckConstraint(
            "(status IN ('accepted', 'declined') AND responded_at IS NOT NULL AND responded_by_id IS NOT NULL) "
            "OR status IN ('pending', 'cancelled', 'expired')",
            name='ck_invitation_response'),
        {'mysql_engine': 'InnoDB'},
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        BigId, ForeignKey('projects.id', ondelete='CASCADE', name='fk_invitation_project'))
    invited_by_id: Mapped[int] = mapped_column(
        BigId, ForeignKey('users.id', name='fk_invitation_invited_by'))
    invited_email: Mapped[str] = mapped_column(String(255))
    token_hash: Mapped[str] = mapped_column(CHAR(64))  # SHA-256 del token que viaja en el correo
    message: Mapped[Optional[str]] = mapped_column(String(1000))
    status: Mapped[InvitationStatus] = mapped_column(
        _enum(InvitationStatus, 'invitation_status'), default=InvitationStatus.pending, server_default='pending')
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    responded_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    responded_by_id: Mapped[Optional[int]] = mapped_column(
        BigId, ForeignKey('users.id', name='fk_invitation_responded_by'))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, server_default=NOW)
    pending_project_id: Mapped[Optional[int]] = mapped_column(
        BigId, Computed("CASE WHEN status = 'pending' THEN project_id ELSE NULL END", persisted=False))

    project: Mapped[Project] = relationship(back_populates='invitations')
    invited_by: Mapped[User] = relationship(foreign_keys=[invited_by_id])
    responded_by: Mapped[Optional[User]] = relationship(foreign_keys=[responded_by_id])


class MilestoneTemplate(Base):
    __tablename__ = 'milestone_templates'
    __table_args__ = (
        UniqueConstraint('stage', 'position', name='uq_template_stage_position'),
        {'mysql_engine': 'InnoDB'},
    )

    id: Mapped[int] = mapped_column(SmallId, primary_key=True, autoincrement=True)
    stage: Mapped[Stage] = mapped_column(_enum(Stage, 'stage'))
    position: Mapped[int] = mapped_column(USmall)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[Optional[str]] = mapped_column(String(500))


class Milestone(Base):
    __tablename__ = 'milestones'
    __table_args__ = (
        UniqueConstraint('project_id', 'stage', 'position', name='uq_milestone_position'),
        Index('ix_milestone_due', 'due_date', 'status'),
        CheckConstraint("(status = 'approved') = (approved_at IS NOT NULL)", name='ck_milestone_approved'),
        {'mysql_engine': 'InnoDB'},
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        BigId, ForeignKey('projects.id', ondelete='CASCADE', name='fk_milestone_project'))
    template_id: Mapped[Optional[int]] = mapped_column(
        SmallId, ForeignKey('milestone_templates.id', ondelete='SET NULL', name='fk_milestone_template'))
    stage: Mapped[Stage] = mapped_column(_enum(Stage, 'stage'))
    position: Mapped[int] = mapped_column(USmall)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[Optional[str]] = mapped_column(Text)
    due_date: Mapped[Optional[date]] = mapped_column(Date)
    status: Mapped[MilestoneStatus] = mapped_column(
        _enum(MilestoneStatus, 'milestone_status'), default=MilestoneStatus.pending, server_default='pending')
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, server_default=NOW)

    project: Mapped[Project] = relationship(back_populates='milestones')
    submissions: Mapped[list['Submission']] = relationship(
        back_populates='milestone', cascade='all, delete-orphan', passive_deletes=True,
        order_by='Submission.version')


class Submission(Base):
    __tablename__ = 'submissions'
    __table_args__ = (
        UniqueConstraint('milestone_id', 'version', name='uq_submission_version'),
        Index('ix_submission_user', 'submitted_by_id'),
        CheckConstraint("url LIKE 'http://%' OR url LIKE 'https://%'", name='ck_submission_url'),
        {'mysql_engine': 'InnoDB'},
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    milestone_id: Mapped[int] = mapped_column(
        BigId, ForeignKey('milestones.id', ondelete='CASCADE', name='fk_submission_milestone'))
    submitted_by_id: Mapped[int] = mapped_column(
        BigId, ForeignKey('users.id', name='fk_submission_user'))
    version: Mapped[int] = mapped_column(UInt)
    url: Mapped[str] = mapped_column(String(500))  # enlace a Drive, GitHub u Overleaf, no el archivo
    note: Mapped[Optional[str]] = mapped_column(Text)
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, server_default=NOW)

    milestone: Mapped[Milestone] = relationship(back_populates='submissions')
    submitted_by: Mapped[User] = relationship(foreign_keys=[submitted_by_id])
    reviews: Mapped[list['Review']] = relationship(
        back_populates='submission', cascade='all, delete-orphan', passive_deletes=True,
        order_by='Review.id')


class Review(Base):
    __tablename__ = 'reviews'
    __table_args__ = (
        Index('ix_review_submission', 'submission_id', 'created_at'),
        Index('ix_review_reviewer', 'reviewer_id'),
        CheckConstraint(
            "decision = 'approved' OR (comment IS NOT NULL AND LENGTH(TRIM(comment)) > 0)",
            name='ck_review_comment'),
        {'mysql_engine': 'InnoDB'},
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    submission_id: Mapped[int] = mapped_column(
        BigId, ForeignKey('submissions.id', ondelete='CASCADE', name='fk_review_submission'))
    reviewer_id: Mapped[int] = mapped_column(
        BigId, ForeignKey('users.id', name='fk_review_reviewer'))
    decision: Mapped[ReviewDecision] = mapped_column(_enum(ReviewDecision, 'review_decision'))
    comment: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, server_default=NOW)

    submission: Mapped[Submission] = relationship(back_populates='reviews')
    reviewer: Mapped[User] = relationship(foreign_keys=[reviewer_id])


# ---------------------------------------------------------------------
# Objetos que no son tablas: la vista del panel y los datos semilla.
# ---------------------------------------------------------------------
PROGRESS_VIEW_SQL = """
CREATE VIEW v_project_progress AS
SELECT
  p.id AS project_id, p.student_id, p.supervisor_id, p.current_stage,
  COUNT(m.id) AS total_milestones,
  COALESCE(SUM(m.status = 'approved'), 0) AS approved_milestones,
  COALESCE(SUM(m.status <> 'approved' AND m.due_date IS NOT NULL
               AND m.due_date < CURRENT_DATE), 0) AS overdue_milestones,
  ROUND(100 * COALESCE(SUM(m.status = 'approved'), 0) / NULLIF(COUNT(m.id), 0), 1) AS progress_pct
FROM projects p
LEFT JOIN milestones m ON m.project_id = p.id
GROUP BY p.id, p.student_id, p.supervisor_id, p.current_stage
"""

SEED_TEMPLATES = [
    ('T1', 1, 'Estado del arte', 'Revisión de la literatura y de los trabajos relacionados'),
    ('T1', 2, 'Metodología', 'Definición de la metodología y del plan de trabajo'),
    ('T2', 1, 'Desarrollo', 'Construcción de la solución'),
    ('T2', 2, 'Resultados', 'Obtención y análisis de los resultados'),
    ('T2', 3, 'Redacción del proyecto de titulación', 'Documento final del trabajo'),
]


def create_all_with_views(engine) -> None:
    """Crea tablas, vista y plantillas. Es idempotente: se puede llamar en cada arranque."""
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(text('DROP VIEW IF EXISTS v_project_progress'))
        conn.execute(text(PROGRESS_VIEW_SQL))
        if conn.execute(text('SELECT COUNT(*) FROM milestone_templates')).scalar() == 0:
            for stage, position, title, description in SEED_TEMPLATES:
                conn.execute(
                    text('INSERT INTO milestone_templates (stage, position, title, description) '
                         'VALUES (:s, :p, :t, :d)'),
                    {'s': stage, 'p': position, 't': title, 'd': description})
