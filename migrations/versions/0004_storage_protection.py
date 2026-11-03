"""Add isolated simulated storage protection tables. No existing data is modified.

Revision ID: 0004
Revises: 0003
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

# Frozen DDL: intentionally does not import live ORM metadata.
SQL = r"""
CREATE TABLE storage_nodes (
	id UUID NOT NULL,
	node_key TEXT NOT NULL,
	simulated BOOLEAN DEFAULT true NOT NULL,
	health TEXT NOT NULL,
	observation JSONB NOT NULL,
	observed_at TIMESTAMP WITH TIME ZONE NOT NULL,
	CONSTRAINT pk_storage_nodes PRIMARY KEY (id),
	CONSTRAINT uq_storage_nodes_key UNIQUE (node_key),
	CONSTRAINT ck_storage_nodes_simulation_only CHECK (simulated = true),
	CONSTRAINT ck_storage_nodes_approved_node CHECK (node_key IN ('sim-storage-01','sim-storage-02','sim-storage-03')),
	CONSTRAINT ck_storage_nodes_valid_health CHECK (health IN ('HEALTHY','DEGRADED'))
);

CREATE TABLE storage_backup_jobs (
	id UUID NOT NULL,
	node_id UUID NOT NULL,
	idempotency_key UUID NOT NULL,
	simulated BOOLEAN DEFAULT true NOT NULL,
	failure_category TEXT NOT NULL,
	recovery_outcome TEXT NOT NULL,
	status TEXT NOT NULL,
	evidence JSONB NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	CONSTRAINT pk_storage_backup_jobs PRIMARY KEY (id),
	CONSTRAINT uq_storage_backup_jobs_request UNIQUE (idempotency_key),
	CONSTRAINT ck_storage_backup_jobs_simulation_only CHECK (simulated = true),
	CONSTRAINT ck_storage_backup_jobs_valid_status CHECK (status IN ('PENDING','RUNNING','FAILED','RETRYING','SUCCEEDED')),
	CONSTRAINT ck_storage_backup_jobs_approved_failure CHECK (failure_category IN ('CAPACITY','NODE_UNREACHABLE','CREDENTIALS_EXPIRED','JOB_TIMEOUT','INTEGRITY')),
	CONSTRAINT ck_storage_backup_jobs_approved_outcome CHECK (recovery_outcome IN ('SUCCESS','ACTION_FAILURE','VERIFICATION_FAILURE')),
	CONSTRAINT ck_storage_backup_jobs_updated_order CHECK (updated_at >= created_at),
	CONSTRAINT fk_storage_backup_jobs_node_id_storage_nodes FOREIGN KEY(node_id) REFERENCES storage_nodes (id) ON DELETE RESTRICT
);

CREATE INDEX ix_storage_backup_jobs_node_created ON storage_backup_jobs (node_id, created_at);

CREATE INDEX ix_storage_backup_jobs_status_created ON storage_backup_jobs (status, created_at);

CREATE TABLE storage_incidents (
	id UUID NOT NULL,
	node_id UUID NOT NULL,
	job_id UUID NOT NULL,
	fingerprint TEXT NOT NULL,
	failure_category TEXT NOT NULL,
	runbook_id TEXT NOT NULL,
	state TEXT NOT NULL,
	attempt_count INTEGER NOT NULL,
	occurrences INTEGER NOT NULL,
	version INTEGER NOT NULL,
	detected_at TIMESTAMP WITH TIME ZONE NOT NULL,
	resolved_at TIMESTAMP WITH TIME ZONE,
	CONSTRAINT pk_storage_incidents PRIMARY KEY (id),
	CONSTRAINT ck_storage_incidents_valid_state CHECK (state IN ('DETECTED','INVESTIGATING','REMEDIATING','VERIFYING','RECOVERY_VERIFIED','ESCALATION_REQUIRED')),
	CONSTRAINT ck_storage_incidents_bounded_attempts CHECK (attempt_count BETWEEN 0 AND 3),
	CONSTRAINT ck_storage_incidents_positive_counts CHECK (occurrences BETWEEN 1 AND 10 AND version > 0),
	CONSTRAINT ck_storage_incidents_approved_failure CHECK (failure_category IN ('CAPACITY','NODE_UNREACHABLE','CREDENTIALS_EXPIRED','JOB_TIMEOUT','INTEGRITY')),
	CONSTRAINT ck_storage_incidents_resolved_order CHECK (resolved_at IS NULL OR resolved_at >= detected_at),
	CONSTRAINT ck_storage_incidents_verified_timestamp CHECK ((state = 'RECOVERY_VERIFIED' AND resolved_at IS NOT NULL) OR (state <> 'RECOVERY_VERIFIED' AND resolved_at IS NULL)),
	CONSTRAINT fk_storage_incidents_node_id_storage_nodes FOREIGN KEY(node_id) REFERENCES storage_nodes (id) ON DELETE RESTRICT,
	CONSTRAINT fk_storage_incidents_job_id_storage_backup_jobs FOREIGN KEY(job_id) REFERENCES storage_backup_jobs (id) ON DELETE RESTRICT
);

CREATE UNIQUE INDEX ix_storage_incidents_active_fingerprint ON storage_incidents (fingerprint) WHERE state <> 'RECOVERY_VERIFIED';

CREATE UNIQUE INDEX ix_storage_incidents_active_node ON storage_incidents (node_id) WHERE state <> 'RECOVERY_VERIFIED';

CREATE INDEX ix_storage_incidents_detected ON storage_incidents (detected_at);

CREATE TABLE storage_incident_events (
	id UUID NOT NULL,
	incident_id UUID NOT NULL,
	sequence INTEGER NOT NULL,
	event_name TEXT NOT NULL,
	state TEXT NOT NULL,
	request_id UUID NOT NULL,
	evidence JSONB NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	CONSTRAINT pk_storage_incident_events PRIMARY KEY (id),
	CONSTRAINT uq_storage_events_sequence UNIQUE (incident_id, sequence),
	CONSTRAINT ck_storage_incident_events_positive_sequence CHECK (sequence > 0),
	CONSTRAINT ck_storage_incident_events_valid_state CHECK (state IN ('DETECTED','INVESTIGATING','REMEDIATING','VERIFYING','RECOVERY_VERIFIED','ESCALATION_REQUIRED')),
	CONSTRAINT fk_storage_incident_events_incident_id_storage_incidents FOREIGN KEY(incident_id) REFERENCES storage_incidents (id) ON DELETE RESTRICT
);

CREATE TABLE storage_remediation_attempts (
	id UUID NOT NULL,
	incident_id UUID NOT NULL,
	idempotency_key UUID NOT NULL,
	number INTEGER NOT NULL,
	action TEXT NOT NULL,
	status TEXT NOT NULL,
	action_applied BOOLEAN NOT NULL,
	recovery_verified BOOLEAN NOT NULL,
	failure_category TEXT,
	evidence JSONB NOT NULL,
	request_id UUID NOT NULL,
	started_at TIMESTAMP WITH TIME ZONE NOT NULL,
	finished_at TIMESTAMP WITH TIME ZONE NOT NULL,
	CONSTRAINT pk_storage_remediation_attempts PRIMARY KEY (id),
	CONSTRAINT uq_storage_attempts_request UNIQUE (incident_id, idempotency_key),
	CONSTRAINT ck_storage_remediation_attempts_bounded_number CHECK (number BETWEEN 1 AND 3),
	CONSTRAINT uq_storage_attempts_number UNIQUE (incident_id, number),
	CONSTRAINT ck_storage_remediation_attempts_valid_status CHECK (status IN ('SUCCEEDED','FAILED')),
	CONSTRAINT ck_storage_remediation_attempts_finished_order CHECK (finished_at >= started_at),
	CONSTRAINT ck_storage_remediation_attempts_consistent_outcome CHECK ((status = 'SUCCEEDED' AND action_applied = true AND recovery_verified = true AND failure_category IS NULL) OR (status = 'FAILED' AND recovery_verified = false AND failure_category IS NOT NULL AND failure_category IN ('ACTION_FAILURE','VERIFICATION_FAILURE'))),
	CONSTRAINT ck_storage_remediation_attempts_approved_action CHECK (action IN ('simulate-capacity-release','simulate-connectivity-restore','simulate-credential-refresh','simulate-backup-retry','simulate-clean-backup')),
	CONSTRAINT fk_storage_remediation_attempts_incident_id_storage_incidents FOREIGN KEY(incident_id) REFERENCES storage_incidents (id) ON DELETE RESTRICT
);
"""


def upgrade():
    for statement in SQL.split(";"):
        if statement.strip():
            op.execute(statement)


def downgrade():
    op.drop_table("storage_remediation_attempts")
    op.drop_table("storage_incident_events")
    op.drop_table("storage_incidents")
    op.drop_table("storage_backup_jobs")
    op.drop_table("storage_nodes")
