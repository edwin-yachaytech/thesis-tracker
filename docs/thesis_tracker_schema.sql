-- =====================================================================
-- Sistema de seguimiento de titulación - esquema MySQL 8.0.16 o superior
-- (equivale a app/models.py y a la migración 0001; updated_at lo actualiza la aplicación)
-- El estudiante invita a su tutor por correo; el tutor acepta o rechaza.
-- Un único proyecto cubre Titulación 1 (T1) y Titulación 2 (T2).
-- =====================================================================

-- La conexión debe usar utf8mb4: sin esto las tildes de los datos semilla se corrompen.
SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS thesis_tracker
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE thesis_tracker;

-- ---------------------------------------------------------------------
-- 1. Usuarios. No hay rol global: ser estudiante o tutor depende del
--    proyecto (projects.student_id / projects.supervisor_id).
-- ---------------------------------------------------------------------
CREATE TABLE users (
  id                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  email             VARCHAR(255)    NOT NULL,
  username          VARCHAR(50)     NOT NULL,
  full_name         VARCHAR(120)    NOT NULL,
  password_hash     VARCHAR(255)    NULL,
  auth_provider     ENUM('local', 'github') NOT NULL DEFAULT 'local',
  provider_user_id  VARCHAR(64)     NULL,
  is_active         BOOLEAN         NOT NULL DEFAULT TRUE,
  created_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_users_email (email),
  UNIQUE KEY uq_users_username (username),
  UNIQUE KEY uq_users_provider (auth_provider, provider_user_id),
  CONSTRAINT ck_users_auth CHECK (
    (auth_provider = 'local'  AND password_hash IS NOT NULL AND provider_user_id IS NULL)
    OR
    (auth_provider <> 'local' AND password_hash IS NULL     AND provider_user_id IS NOT NULL)
  )
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 2. Sesiones (refresh tokens con rotación). Solo se guarda el hash.
-- ---------------------------------------------------------------------
CREATE TABLE refresh_tokens (
  id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id      BIGINT UNSIGNED NOT NULL,
  token_hash   CHAR(64)        NOT NULL,
  remember_me  BOOLEAN         NOT NULL DEFAULT FALSE,
  expires_at   DATETIME        NOT NULL,
  revoked_at   DATETIME        NULL,
  created_at   DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_refresh_token_hash (token_hash),
  KEY ix_refresh_user (user_id),
  CONSTRAINT fk_refresh_user FOREIGN KEY (user_id)
    REFERENCES users (id) ON DELETE CASCADE
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 3. Proyectos. Un estudiante tiene como máximo un proyecto no archivado.
--    supervisor_id es NULL hasta que un tutor acepta la invitación.
-- ---------------------------------------------------------------------
CREATE TABLE projects (
  id                      BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  student_id              BIGINT UNSIGNED NOT NULL,
  supervisor_id           BIGINT UNSIGNED NULL,
  title                   VARCHAR(200)    NOT NULL,
  description             TEXT            NULL,
  status                  ENUM('awaiting_supervisor', 'active', 'completed', 'archived')
                          NOT NULL DEFAULT 'awaiting_supervisor',
  current_stage           ENUM('T1', 'T2') NOT NULL DEFAULT 'T1',
  supervisor_accepted_at  DATETIME        NULL,
  stage_changed_at        DATETIME        NULL,
  completed_at            DATETIME        NULL,
  created_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  -- Columna generada: vale NULL cuando el proyecto está archivado, así el
  -- índice único solo limita los proyectos abiertos de cada estudiante.
  open_student_id         BIGINT UNSIGNED
    GENERATED ALWAYS AS (CASE WHEN status = 'archived' THEN NULL ELSE student_id END) VIRTUAL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_projects_one_open_per_student (open_student_id),
  KEY ix_projects_student (student_id),
  KEY ix_projects_supervisor (supervisor_id, status),
  CONSTRAINT fk_projects_student FOREIGN KEY (student_id)
    REFERENCES users (id),
  CONSTRAINT fk_projects_supervisor FOREIGN KEY (supervisor_id)
    REFERENCES users (id),
  CONSTRAINT ck_projects_supervisor_status CHECK (
    (status = 'awaiting_supervisor' AND supervisor_id IS NULL)
    OR (status IN ('active', 'completed') AND supervisor_id IS NOT NULL)
    OR status = 'archived'
  ),
  CONSTRAINT ck_projects_not_self CHECK (supervisor_id IS NULL OR supervisor_id <> student_id)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 4. Invitaciones al tutor. El correo lleva un token; aquí solo su hash.
--    Un proyecto puede tener una sola invitación pendiente a la vez.
-- ---------------------------------------------------------------------
CREATE TABLE supervision_invitations (
  id               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  project_id       BIGINT UNSIGNED NOT NULL,
  invited_by_id    BIGINT UNSIGNED NOT NULL,
  invited_email    VARCHAR(255)    NOT NULL,
  token_hash       CHAR(64)        NOT NULL,
  message          VARCHAR(1000)   NULL,
  status           ENUM('pending', 'accepted', 'declined', 'cancelled', 'expired')
                   NOT NULL DEFAULT 'pending',
  expires_at       DATETIME        NOT NULL,
  responded_at     DATETIME        NULL,
  responded_by_id  BIGINT UNSIGNED NULL,
  created_at       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  pending_project_id BIGINT UNSIGNED
    GENERATED ALWAYS AS (CASE WHEN status = 'pending' THEN project_id ELSE NULL END) VIRTUAL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_invitation_token (token_hash),
  UNIQUE KEY uq_invitation_one_pending (pending_project_id),
  KEY ix_invitation_project (project_id),
  KEY ix_invitation_email (invited_email, status),
  CONSTRAINT fk_invitation_project FOREIGN KEY (project_id)
    REFERENCES projects (id) ON DELETE CASCADE,
  CONSTRAINT fk_invitation_invited_by FOREIGN KEY (invited_by_id)
    REFERENCES users (id),
  CONSTRAINT fk_invitation_responded_by FOREIGN KEY (responded_by_id)
    REFERENCES users (id),
  CONSTRAINT ck_invitation_response CHECK (
    (status IN ('accepted', 'declined') AND responded_at IS NOT NULL AND responded_by_id IS NOT NULL)
    OR status IN ('pending', 'cancelled', 'expired')
  )
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 5. Plantillas de hitos por etapa (datos del sistema, no de la universidad).
--    Al aceptar la invitación se copian al proyecto como hitos.
-- ---------------------------------------------------------------------
CREATE TABLE milestone_templates (
  id           SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
  stage        ENUM('T1', 'T2')  NOT NULL,
  position     SMALLINT UNSIGNED NOT NULL,
  title        VARCHAR(200)      NOT NULL,
  description  VARCHAR(500)      NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_template_stage_position (stage, position)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 6. Hitos de un proyecto. El tutor puede agregar, editar o quitar hitos.
--    Estados: pending -> submitted -> approved | changes_requested
-- ---------------------------------------------------------------------
CREATE TABLE milestones (
  id           BIGINT UNSIGNED   NOT NULL AUTO_INCREMENT,
  project_id   BIGINT UNSIGNED   NOT NULL,
  template_id  SMALLINT UNSIGNED NULL,
  stage        ENUM('T1', 'T2')  NOT NULL,
  position     SMALLINT UNSIGNED NOT NULL,
  title        VARCHAR(200)      NOT NULL,
  description  TEXT              NULL,
  due_date     DATE              NULL,
  status       ENUM('pending', 'submitted', 'changes_requested', 'approved')
               NOT NULL DEFAULT 'pending',
  approved_at  DATETIME          NULL,
  created_at   DATETIME          NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at   DATETIME          NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_milestone_position (project_id, stage, position),
  KEY ix_milestone_due (due_date, status),
  CONSTRAINT fk_milestone_project FOREIGN KEY (project_id)
    REFERENCES projects (id) ON DELETE CASCADE,
  CONSTRAINT fk_milestone_template FOREIGN KEY (template_id)
    REFERENCES milestone_templates (id) ON DELETE SET NULL,
  CONSTRAINT ck_milestone_approved CHECK ((status = 'approved') = (approved_at IS NOT NULL))
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 7. Entregas. Cada entrega es una versión nueva; nunca se sobrescribe.
--    Se guarda un enlace (Drive, GitHub, Overleaf), no el archivo.
-- ---------------------------------------------------------------------
CREATE TABLE submissions (
  id               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  milestone_id     BIGINT UNSIGNED NOT NULL,
  submitted_by_id  BIGINT UNSIGNED NOT NULL,
  version          INT UNSIGNED    NOT NULL,
  url              VARCHAR(500)    NOT NULL,
  note             TEXT            NULL,
  submitted_at     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_submission_version (milestone_id, version),
  KEY ix_submission_user (submitted_by_id),
  CONSTRAINT fk_submission_milestone FOREIGN KEY (milestone_id)
    REFERENCES milestones (id) ON DELETE CASCADE,
  CONSTRAINT fk_submission_user FOREIGN KEY (submitted_by_id)
    REFERENCES users (id),
  CONSTRAINT ck_submission_url CHECK (url LIKE 'http://%' OR url LIKE 'https://%')
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 8. Revisiones del tutor. Se registran y no se editan.
-- ---------------------------------------------------------------------
CREATE TABLE reviews (
  id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  submission_id  BIGINT UNSIGNED NOT NULL,
  reviewer_id    BIGINT UNSIGNED NOT NULL,
  decision       ENUM('comment', 'approved', 'changes_requested') NOT NULL,
  comment        TEXT            NULL,
  created_at     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_review_submission (submission_id, created_at),
  KEY ix_review_reviewer (reviewer_id),
  CONSTRAINT fk_review_submission FOREIGN KEY (submission_id)
    REFERENCES submissions (id) ON DELETE CASCADE,
  CONSTRAINT fk_review_reviewer FOREIGN KEY (reviewer_id)
    REFERENCES users (id),
  CONSTRAINT ck_review_comment CHECK (
    decision = 'approved' OR (comment IS NOT NULL AND LENGTH(TRIM(comment)) > 0)
  )
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Vista del panel de avance (porcentaje y atrasos por proyecto)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_project_progress AS
SELECT
  p.id            AS project_id,
  p.student_id,
  p.supervisor_id,
  p.current_stage,
  COUNT(m.id)     AS total_milestones,
  COALESCE(SUM(m.status = 'approved'), 0) AS approved_milestones,
  COALESCE(SUM(m.status <> 'approved' AND m.due_date IS NOT NULL
               AND m.due_date < CURRENT_DATE), 0) AS overdue_milestones,
  ROUND(100 * COALESCE(SUM(m.status = 'approved'), 0) / NULLIF(COUNT(m.id), 0), 1) AS progress_pct
FROM projects p
LEFT JOIN milestones m ON m.project_id = p.id
GROUP BY p.id, p.student_id, p.supervisor_id, p.current_stage;

-- ---------------------------------------------------------------------
-- Datos semilla: plantillas de hitos por etapa
-- ---------------------------------------------------------------------
INSERT INTO milestone_templates (stage, position, title, description) VALUES
  ('T1', 1, 'Estado del arte', 'Revisión de la literatura y de los trabajos relacionados'),
  ('T1', 2, 'Metodología', 'Definición de la metodología y del plan de trabajo'),
  ('T2', 1, 'Desarrollo', 'Construcción de la solución'),
  ('T2', 2, 'Resultados', 'Obtención y análisis de los resultados'),
  ('T2', 3, 'Redacción del proyecto de titulación', 'Documento final del trabajo');
