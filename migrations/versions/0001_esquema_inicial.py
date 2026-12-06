"""Esquema inicial: 8 tablas, vista de avance y plantillas de hitos.

Revision ID: 0001
Revises: 
Create Date: 2026-12-01 11:04:52.883351

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('milestone_templates',
    sa.Column('id', sa.SmallInteger().with_variant(mysql.SMALLINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('stage', sa.Enum('T1', 'T2', name='stage'), nullable=False),
    sa.Column('position', sa.SmallInteger().with_variant(mysql.SMALLINT(unsigned=True), 'mysql'), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('description', sa.String(length=500), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('stage', 'position', name='uq_template_stage_position'),
    mysql_engine='InnoDB'
    )
    op.create_table('users',
    sa.Column('id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('username', sa.String(length=50), nullable=False),
    sa.Column('full_name', sa.String(length=120), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=True),
    sa.Column('auth_provider', sa.Enum('local', 'github', name='auth_provider'), server_default='local', nullable=False),
    sa.Column('provider_user_id', sa.String(length=64), nullable=True),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.CheckConstraint("(auth_provider = 'local' AND password_hash IS NOT NULL AND provider_user_id IS NULL) OR (auth_provider <> 'local' AND password_hash IS NULL AND provider_user_id IS NOT NULL)", name='ck_users_auth'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('auth_provider', 'provider_user_id', name='uq_users_provider'),
    sa.UniqueConstraint('email', name='uq_users_email'),
    sa.UniqueConstraint('username', name='uq_users_username'),
    mysql_engine='InnoDB'
    )
    op.create_table('projects',
    sa.Column('id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('student_id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), nullable=False),
    sa.Column('supervisor_id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), nullable=True),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('status', sa.Enum('awaiting_supervisor', 'active', 'completed', 'archived', name='project_status'), server_default='awaiting_supervisor', nullable=False),
    sa.Column('current_stage', sa.Enum('T1', 'T2', name='stage'), server_default='T1', nullable=False),
    sa.Column('supervisor_accepted_at', sa.DateTime(), nullable=True),
    sa.Column('stage_changed_at', sa.DateTime(), nullable=True),
    sa.Column('completed_at', sa.DateTime(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.Column('open_student_id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), sa.Computed("CASE WHEN status = 'archived' THEN NULL ELSE student_id END", persisted=False), nullable=True),
    sa.CheckConstraint("(status = 'awaiting_supervisor' AND supervisor_id IS NULL) OR (status IN ('active', 'completed') AND supervisor_id IS NOT NULL) OR status = 'archived'", name='ck_projects_supervisor_status'),
    sa.CheckConstraint('supervisor_id IS NULL OR supervisor_id <> student_id', name='ck_projects_not_self'),
    sa.ForeignKeyConstraint(['student_id'], ['users.id'], name='fk_projects_student'),
    sa.ForeignKeyConstraint(['supervisor_id'], ['users.id'], name='fk_projects_supervisor'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('open_student_id', name='uq_projects_one_open_per_student'),
    mysql_engine='InnoDB'
    )
    with op.batch_alter_table('projects', schema=None) as batch_op:
        batch_op.create_index('ix_projects_student', ['student_id'], unique=False)
        batch_op.create_index('ix_projects_supervisor', ['supervisor_id', 'status'], unique=False)

    op.create_table('refresh_tokens',
    sa.Column('id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('user_id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), nullable=False),
    sa.Column('token_hash', sa.CHAR(length=64), nullable=False),
    sa.Column('remember_me', sa.Boolean(), server_default=sa.text('0'), nullable=False),
    sa.Column('expires_at', sa.DateTime(), nullable=False),
    sa.Column('revoked_at', sa.DateTime(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name='fk_refresh_user', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('token_hash', name='uq_refresh_token_hash'),
    mysql_engine='InnoDB'
    )
    with op.batch_alter_table('refresh_tokens', schema=None) as batch_op:
        batch_op.create_index('ix_refresh_user', ['user_id'], unique=False)

    op.create_table('milestones',
    sa.Column('id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('project_id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), nullable=False),
    sa.Column('template_id', sa.SmallInteger().with_variant(mysql.SMALLINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), nullable=True),
    sa.Column('stage', sa.Enum('T1', 'T2', name='stage'), nullable=False),
    sa.Column('position', sa.SmallInteger().with_variant(mysql.SMALLINT(unsigned=True), 'mysql'), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('due_date', sa.Date(), nullable=True),
    sa.Column('status', sa.Enum('pending', 'submitted', 'changes_requested', 'approved', name='milestone_status'), server_default='pending', nullable=False),
    sa.Column('approved_at', sa.DateTime(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.CheckConstraint("(status = 'approved') = (approved_at IS NOT NULL)", name='ck_milestone_approved'),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], name='fk_milestone_project', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['template_id'], ['milestone_templates.id'], name='fk_milestone_template', ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('project_id', 'stage', 'position', name='uq_milestone_position'),
    mysql_engine='InnoDB'
    )
    with op.batch_alter_table('milestones', schema=None) as batch_op:
        batch_op.create_index('ix_milestone_due', ['due_date', 'status'], unique=False)

    op.create_table('supervision_invitations',
    sa.Column('id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('project_id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), nullable=False),
    sa.Column('invited_by_id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), nullable=False),
    sa.Column('invited_email', sa.String(length=255), nullable=False),
    sa.Column('token_hash', sa.CHAR(length=64), nullable=False),
    sa.Column('message', sa.String(length=1000), nullable=True),
    sa.Column('status', sa.Enum('pending', 'accepted', 'declined', 'cancelled', 'expired', name='invitation_status'), server_default='pending', nullable=False),
    sa.Column('expires_at', sa.DateTime(), nullable=False),
    sa.Column('responded_at', sa.DateTime(), nullable=True),
    sa.Column('responded_by_id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.Column('pending_project_id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), sa.Computed("CASE WHEN status = 'pending' THEN project_id ELSE NULL END", persisted=False), nullable=True),
    sa.CheckConstraint("(status IN ('accepted', 'declined') AND responded_at IS NOT NULL AND responded_by_id IS NOT NULL) OR status IN ('pending', 'cancelled', 'expired')", name='ck_invitation_response'),
    sa.ForeignKeyConstraint(['invited_by_id'], ['users.id'], name='fk_invitation_invited_by'),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], name='fk_invitation_project', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['responded_by_id'], ['users.id'], name='fk_invitation_responded_by'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('pending_project_id', name='uq_invitation_one_pending'),
    sa.UniqueConstraint('token_hash', name='uq_invitation_token'),
    mysql_engine='InnoDB'
    )
    with op.batch_alter_table('supervision_invitations', schema=None) as batch_op:
        batch_op.create_index('ix_invitation_email', ['invited_email', 'status'], unique=False)
        batch_op.create_index('ix_invitation_project', ['project_id'], unique=False)

    op.create_table('submissions',
    sa.Column('id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('milestone_id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), nullable=False),
    sa.Column('submitted_by_id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), nullable=False),
    sa.Column('version', sa.Integer().with_variant(mysql.INTEGER(unsigned=True), 'mysql'), nullable=False),
    sa.Column('url', sa.String(length=500), nullable=False),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('submitted_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.CheckConstraint("url LIKE 'http://%' OR url LIKE 'https://%'", name='ck_submission_url'),
    sa.ForeignKeyConstraint(['milestone_id'], ['milestones.id'], name='fk_submission_milestone', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['submitted_by_id'], ['users.id'], name='fk_submission_user'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('milestone_id', 'version', name='uq_submission_version'),
    mysql_engine='InnoDB'
    )
    with op.batch_alter_table('submissions', schema=None) as batch_op:
        batch_op.create_index('ix_submission_user', ['submitted_by_id'], unique=False)

    op.create_table('reviews',
    sa.Column('id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), autoincrement=True, nullable=False),
    sa.Column('submission_id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), nullable=False),
    sa.Column('reviewer_id', sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'), nullable=False),
    sa.Column('decision', sa.Enum('comment', 'approved', 'changes_requested', name='review_decision'), nullable=False),
    sa.Column('comment', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    sa.CheckConstraint("decision = 'approved' OR (comment IS NOT NULL AND LENGTH(TRIM(comment)) > 0)", name='ck_review_comment'),
    sa.ForeignKeyConstraint(['reviewer_id'], ['users.id'], name='fk_review_reviewer'),
    sa.ForeignKeyConstraint(['submission_id'], ['submissions.id'], name='fk_review_submission', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    mysql_engine='InnoDB'
    )
    with op.batch_alter_table('reviews', schema=None) as batch_op:
        batch_op.create_index('ix_review_reviewer', ['reviewer_id'], unique=False)
        batch_op.create_index('ix_review_submission', ['submission_id', 'created_at'], unique=False)


    # La vista del panel y las plantillas de hitos se escriben a mano: Alembic no las detecta.
    op.execute("""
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
    """)
    templates = sa.table('milestone_templates', sa.column('stage', sa.String), sa.column('position', sa.Integer),
                         sa.column('title', sa.String), sa.column('description', sa.String))
    op.bulk_insert(templates, [
        {'stage': 'T1', 'position': 1, 'title': 'Estado del arte', 'description': 'Revisión de la literatura y de los trabajos relacionados'},
        {'stage': 'T1', 'position': 2, 'title': 'Metodología', 'description': 'Definición de la metodología y del plan de trabajo'},
        {'stage': 'T2', 'position': 1, 'title': 'Desarrollo', 'description': 'Construcción de la solución'},
        {'stage': 'T2', 'position': 2, 'title': 'Resultados', 'description': 'Obtención y análisis de los resultados'},
        {'stage': 'T2', 'position': 3, 'title': 'Redacción del proyecto de titulación', 'description': 'Documento final del trabajo'},
    ])


def downgrade() -> None:
    """Borra la vista y las tablas en orden inverso a sus dependencias (con ellas se van sus índices)."""
    op.execute("DROP VIEW IF EXISTS v_project_progress")
    for table in ('reviews', 'submissions', 'milestones', 'supervision_invitations', 'projects',
                  'refresh_tokens', 'users', 'milestone_templates'):
        op.drop_table(table)
