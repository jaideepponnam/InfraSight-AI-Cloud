"""Additive simulation tables, intentionally separate from legacy ETL and HTTP exercises."""

from uuid import uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import mapped_column

from infrasight.db.base import Base

EVIDENCE = JSON().with_variant(JSONB, "postgresql")


def identifier():
    return mapped_column(Uuid, primary_key=True, default=uuid4)


class StorageNode(Base):
    __tablename__ = "storage_nodes"
    __table_args__ = (
        UniqueConstraint("node_key", name="uq_storage_nodes_key"),
        CheckConstraint("simulated = true", name="simulation_only"),
        CheckConstraint(
            "node_key IN ('sim-storage-01','sim-storage-02','sim-storage-03')",
            name="approved_node",
        ),
        CheckConstraint("health IN ('HEALTHY','DEGRADED')", name="valid_health"),
    )
    id = identifier()
    node_key = mapped_column(Text, nullable=False)
    simulated = mapped_column(Boolean, nullable=False, server_default=text("true"))
    health = mapped_column(Text, nullable=False)
    observation = mapped_column(EVIDENCE, nullable=False)
    observed_at = mapped_column(DateTime(timezone=True), nullable=False)


class BackupJob(Base):
    __tablename__ = "storage_backup_jobs"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_storage_backup_jobs_request"),
        CheckConstraint("simulated = true", name="simulation_only"),
        CheckConstraint(
            "status IN ('PENDING','RUNNING','FAILED','RETRYING','SUCCEEDED')", name="valid_status"
        ),
        CheckConstraint(
            "failure_category IN ('CAPACITY','NODE_UNREACHABLE','CREDENTIALS_EXPIRED',"
            "'JOB_TIMEOUT','INTEGRITY')",
            name="approved_failure",
        ),
        CheckConstraint(
            "recovery_outcome IN ('SUCCESS','ACTION_FAILURE','VERIFICATION_FAILURE')",
            name="approved_outcome",
        ),
        CheckConstraint("updated_at >= created_at", name="updated_order"),
        Index("ix_storage_backup_jobs_status_created", "status", "created_at"),
        Index("ix_storage_backup_jobs_node_created", "node_id", "created_at"),
    )
    id = identifier()
    node_id = mapped_column(
        Uuid, ForeignKey("storage_nodes.id", ondelete="RESTRICT"), nullable=False
    )
    idempotency_key = mapped_column(Uuid, nullable=False)
    simulated = mapped_column(Boolean, nullable=False, server_default=text("true"))
    failure_category = mapped_column(Text, nullable=False)
    recovery_outcome = mapped_column(Text, nullable=False)
    status = mapped_column(Text, nullable=False)
    evidence = mapped_column(EVIDENCE, nullable=False)
    created_at = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at = mapped_column(DateTime(timezone=True), nullable=False)


class StorageIncident(Base):
    __tablename__ = "storage_incidents"
    __table_args__ = (
        CheckConstraint(
            "state IN ('DETECTED','INVESTIGATING','REMEDIATING','VERIFYING',"
            "'RECOVERY_VERIFIED','ESCALATION_REQUIRED')",
            name="valid_state",
        ),
        CheckConstraint("attempt_count BETWEEN 0 AND 3", name="bounded_attempts"),
        CheckConstraint("occurrences BETWEEN 1 AND 10 AND version > 0", name="positive_counts"),
        CheckConstraint(
            "failure_category IN ('CAPACITY','NODE_UNREACHABLE','CREDENTIALS_EXPIRED',"
            "'JOB_TIMEOUT','INTEGRITY')",
            name="approved_failure",
        ),
        CheckConstraint(
            "resolved_at IS NULL OR resolved_at >= detected_at",
            name="resolved_order",
        ),
        Index(
            "ix_storage_incidents_active_node",
            "node_id",
            unique=True,
            postgresql_where=text("state <> 'RECOVERY_VERIFIED'"),
            sqlite_where=text("state <> 'RECOVERY_VERIFIED'"),
        ),
        CheckConstraint(
            "(state = 'RECOVERY_VERIFIED' AND resolved_at IS NOT NULL) OR "
            "(state <> 'RECOVERY_VERIFIED' AND resolved_at IS NULL)",
            name="verified_timestamp",
        ),
        Index(
            "ix_storage_incidents_active_fingerprint",
            "fingerprint",
            unique=True,
            postgresql_where=text("state <> 'RECOVERY_VERIFIED'"),
            sqlite_where=text("state <> 'RECOVERY_VERIFIED'"),
        ),
        Index("ix_storage_incidents_detected", "detected_at"),
    )
    id = identifier()
    node_id = mapped_column(
        Uuid, ForeignKey("storage_nodes.id", ondelete="RESTRICT"), nullable=False
    )
    job_id = mapped_column(
        Uuid, ForeignKey("storage_backup_jobs.id", ondelete="RESTRICT"), nullable=False
    )
    fingerprint = mapped_column(Text, nullable=False)
    failure_category = mapped_column(Text, nullable=False)
    runbook_id = mapped_column(Text, nullable=False)
    state = mapped_column(Text, nullable=False)
    attempt_count = mapped_column(Integer, nullable=False)
    occurrences = mapped_column(Integer, nullable=False)
    version = mapped_column(Integer, nullable=False)
    detected_at = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at = mapped_column(DateTime(timezone=True))


class StorageEvent(Base):
    __tablename__ = "storage_incident_events"
    __table_args__ = (
        UniqueConstraint("incident_id", "sequence", name="uq_storage_events_sequence"),
        CheckConstraint("sequence > 0", name="positive_sequence"),
        CheckConstraint(
            "state IN ('DETECTED','INVESTIGATING','REMEDIATING','VERIFYING',"
            "'RECOVERY_VERIFIED','ESCALATION_REQUIRED')",
            name="valid_state",
        ),
    )
    id = identifier()
    incident_id = mapped_column(
        Uuid, ForeignKey("storage_incidents.id", ondelete="RESTRICT"), nullable=False
    )
    sequence = mapped_column(Integer, nullable=False)
    event_name = mapped_column(Text, nullable=False)
    state = mapped_column(Text, nullable=False)
    request_id = mapped_column(Uuid, nullable=False)
    evidence = mapped_column(EVIDENCE, nullable=False)
    created_at = mapped_column(DateTime(timezone=True), nullable=False)


class StorageAttempt(Base):
    __tablename__ = "storage_remediation_attempts"
    __table_args__ = (
        UniqueConstraint("incident_id", "idempotency_key", name="uq_storage_attempts_request"),
        CheckConstraint("number BETWEEN 1 AND 3", name="bounded_number"),
        UniqueConstraint("incident_id", "number", name="uq_storage_attempts_number"),
        CheckConstraint("status IN ('SUCCEEDED','FAILED')", name="valid_status"),
        CheckConstraint("finished_at >= started_at", name="finished_order"),
        CheckConstraint(
            "(status = 'SUCCEEDED' AND action_applied = true AND recovery_verified = true "
            "AND failure_category IS NULL) OR "
            "(status = 'FAILED' AND recovery_verified = false AND failure_category IS NOT NULL "
            "AND failure_category "
            "IN ('ACTION_FAILURE','VERIFICATION_FAILURE'))",
            name="consistent_outcome",
        ),
        CheckConstraint(
            "action IN ('simulate-capacity-release','simulate-connectivity-restore',"
            "'simulate-credential-refresh','simulate-backup-retry','simulate-clean-backup')",
            name="approved_action",
        ),
    )
    id = identifier()
    incident_id = mapped_column(
        Uuid, ForeignKey("storage_incidents.id", ondelete="RESTRICT"), nullable=False
    )
    idempotency_key = mapped_column(Uuid, nullable=False)
    number = mapped_column(Integer, nullable=False)
    action = mapped_column(Text, nullable=False)
    status = mapped_column(Text, nullable=False)
    action_applied = mapped_column(Boolean, nullable=False)
    recovery_verified = mapped_column(Boolean, nullable=False)
    failure_category = mapped_column(Text)
    evidence = mapped_column(EVIDENCE, nullable=False)
    request_id = mapped_column(Uuid, nullable=False)
    started_at = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at = mapped_column(DateTime(timezone=True), nullable=False)


class BackupExecution(Base):
    __tablename__ = "storage_backup_executions"
    __table_args__ = (
        UniqueConstraint("job_id", "execution_number", name="uq_storage_backup_executions_number"),
        CheckConstraint("simulated = true", name="simulation_only"),
        CheckConstraint(
            "(kind = 'INITIAL' AND execution_number = 0 AND remediation_attempt_id IS NULL) OR "
            "(kind = 'RETRY' AND execution_number BETWEEN 1 AND 3 "
            "AND remediation_attempt_id IS NOT NULL)",
            name="execution_identity",
        ),
        CheckConstraint(
            "phase IN ('CONNECT','AUTHORIZE','TRANSFER','VERIFY')",
            name="valid_phase",
        ),
        CheckConstraint("finished_at >= started_at", name="finished_order"),
        CheckConstraint("simulated_duration_seconds >= 0", name="positive_duration"),
        CheckConstraint(
            "(planned_bytes IS NULL AND bytes_transferred IS NULL) OR "
            "(planned_bytes IS NOT NULL AND bytes_transferred IS NOT NULL "
            "AND planned_bytes > 0 AND bytes_transferred BETWEEN 0 AND planned_bytes)",
            name="valid_progress",
        ),
        CheckConstraint(
            "(status = 'SUCCEEDED' AND backup_completed = true AND recovery_verified = true "
            "AND failure_category IS NULL) OR "
            "(status = 'FAILED' AND recovery_verified = false AND failure_category IS NOT NULL "
            "AND failure_category IN ('CAPACITY','NODE_UNREACHABLE','CREDENTIALS_EXPIRED',"
            "'JOB_TIMEOUT','INTEGRITY','VERIFICATION_FAILURE'))",
            name="consistent_outcome",
        ),
        CheckConstraint(
            "status <> 'SUCCEEDED' OR planned_bytes IS NULL OR bytes_transferred = planned_bytes",
            name="complete_transfer",
        ),
        Index("ix_storage_backup_executions_attempt", "remediation_attempt_id"),
    )
    id = identifier()
    job_id = mapped_column(
        Uuid, ForeignKey("storage_backup_jobs.id", ondelete="RESTRICT"), nullable=False
    )
    remediation_attempt_id = mapped_column(
        Uuid, ForeignKey("storage_remediation_attempts.id", ondelete="RESTRICT")
    )
    execution_number = mapped_column(Integer, nullable=False)
    kind = mapped_column(Text, nullable=False)
    phase = mapped_column(Text, nullable=False)
    simulated = mapped_column(Boolean, nullable=False, server_default=text("true"))
    status = mapped_column(Text, nullable=False)
    backup_completed = mapped_column(Boolean, nullable=False)
    recovery_verified = mapped_column(Boolean, nullable=False)
    failure_category = mapped_column(Text)
    planned_bytes = mapped_column(BigInteger)
    bytes_transferred = mapped_column(BigInteger)
    simulated_duration_seconds = mapped_column(Integer, nullable=False)
    request_id = mapped_column(Uuid, nullable=False)
    started_at = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at = mapped_column(DateTime(timezone=True), nullable=False)
