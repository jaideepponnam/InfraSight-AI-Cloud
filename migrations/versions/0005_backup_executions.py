"""Add per-run simulated backup executions without changing existing records.

Revision ID: 0005
Revises: 0004
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

# Frozen PostgreSQL DDL: no imports of live application metadata.
SQL = r"""
CREATE TABLE storage_backup_executions (
	id UUID NOT NULL,
	job_id UUID NOT NULL,
	remediation_attempt_id UUID,
	execution_number INTEGER NOT NULL,
	kind TEXT NOT NULL,
	phase TEXT NOT NULL,
	simulated BOOLEAN DEFAULT true NOT NULL,
	status TEXT NOT NULL,
	backup_completed BOOLEAN NOT NULL,
	recovery_verified BOOLEAN NOT NULL,
	failure_category TEXT,
	planned_bytes BIGINT,
	bytes_transferred BIGINT,
	simulated_duration_seconds INTEGER NOT NULL,
	request_id UUID NOT NULL,
	started_at TIMESTAMP WITH TIME ZONE NOT NULL,
	finished_at TIMESTAMP WITH TIME ZONE NOT NULL,
	CONSTRAINT pk_storage_backup_executions PRIMARY KEY (id),
	CONSTRAINT uq_storage_backup_executions_number UNIQUE (job_id, execution_number),
	CONSTRAINT ck_storage_backup_executions_simulation_only CHECK (simulated = true),
	CONSTRAINT ck_storage_backup_executions_execution_identity CHECK ((kind = 'INITIAL' AND execution_number = 0 AND remediation_attempt_id IS NULL) OR (kind = 'RETRY' AND execution_number BETWEEN 1 AND 3 AND remediation_attempt_id IS NOT NULL)),
	CONSTRAINT ck_storage_backup_executions_valid_phase CHECK (phase IN ('CONNECT','AUTHORIZE','TRANSFER','VERIFY')),
	CONSTRAINT ck_storage_backup_executions_finished_order CHECK (finished_at >= started_at),
	CONSTRAINT ck_storage_backup_executions_positive_duration CHECK (simulated_duration_seconds >= 0),
	CONSTRAINT ck_storage_backup_executions_valid_progress CHECK ((planned_bytes IS NULL AND bytes_transferred IS NULL) OR (planned_bytes IS NOT NULL AND bytes_transferred IS NOT NULL AND planned_bytes > 0 AND bytes_transferred BETWEEN 0 AND planned_bytes)),
	CONSTRAINT ck_storage_backup_executions_consistent_outcome CHECK ((status = 'SUCCEEDED' AND backup_completed = true AND recovery_verified = true AND failure_category IS NULL) OR (status = 'FAILED' AND recovery_verified = false AND failure_category IS NOT NULL AND failure_category IN ('CAPACITY','NODE_UNREACHABLE','CREDENTIALS_EXPIRED','JOB_TIMEOUT','INTEGRITY','VERIFICATION_FAILURE'))),
	CONSTRAINT ck_storage_backup_executions_complete_transfer CHECK (status <> 'SUCCEEDED' OR planned_bytes IS NULL OR bytes_transferred = planned_bytes),
	CONSTRAINT fk_storage_backup_executions_job_id_storage_backup_jobs FOREIGN KEY(job_id) REFERENCES storage_backup_jobs (id) ON DELETE RESTRICT,
	CONSTRAINT fk_storage_backup_executions_remediation_attempt_id_sto_8064 FOREIGN KEY(remediation_attempt_id) REFERENCES storage_remediation_attempts (id) ON DELETE RESTRICT
);

CREATE INDEX ix_storage_backup_executions_attempt ON storage_backup_executions (remediation_attempt_id);
"""


def upgrade():
    for statement in SQL.split(";"):
        if statement.strip():
            op.execute(statement)


def downgrade():
    op.drop_table("storage_backup_executions")
