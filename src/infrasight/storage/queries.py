"""Read-only, bounded projections. This module cannot invoke remediation."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from infrasight.db.models.storage import (
    BackupExecution,
    BackupJob,
    StorageAttempt,
    StorageEvent,
    StorageIncident,
    StorageNode,
)
from infrasight.sre.lifecycle import SREError
from infrasight.storage.runbooks import POLICY, library
from infrasight.storage.verification import verified_recovery


def project(record):
    # No arbitrary bodies, credentials, idempotency keys or internal fingerprints.
    hidden = {"idempotency_key", "fingerprint"}
    result = {}
    for column in record.__table__.columns:
        if column.name in hidden:
            continue
        value = getattr(record, column.name)
        if isinstance(value, UUID):
            value = str(value)
        if isinstance(value, datetime):
            value = (
                value.replace(tzinfo=UTC).isoformat() if value.tzinfo is None else value.isoformat()
            )
        result[column.name] = value
    return result


class StorageQueries:
    def __init__(self, engine):
        self.sessions = sessionmaker(engine, expire_on_commit=False)

    def summary(self, limit=20):
        with self.sessions() as session:
            if session.bind.dialect.name == "postgresql":
                session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
            nodes = session.scalars(select(StorageNode).order_by(StorageNode.node_key)).all()
            jobs = session.scalars(
                select(BackupJob).order_by(BackupJob.created_at.desc(), BackupJob.id).limit(limit)
            ).all()
            incidents = session.scalars(
                select(StorageIncident)
                .order_by(StorageIncident.detected_at.desc(), StorageIncident.id)
                .limit(limit)
            ).all()
            active_records = session.scalars(
                select(StorageIncident)
                .where(StorageIncident.state != "RECOVERY_VERIFIED")
                .order_by(StorageIncident.detected_at.desc())
                .limit(3)
            ).all()
            failed_records = session.scalars(
                select(BackupJob)
                .where(BackupJob.status == "FAILED")
                .order_by(BackupJob.created_at.desc())
                .limit(30)
            ).all()
            return {
                "active_incident_records": [project(i) for i in active_records],
                "failed_job_records": [project(j) for j in failed_records],
                "simulated": True,
                "policy_version": POLICY,
                "nodes": [project(n) for n in nodes],
                "jobs": [project(j) for j in jobs],
                "incidents": [project(i) for i in incidents],
                "runbooks": library(),
                "total_jobs": session.scalar(select(func.count()).select_from(BackupJob)),
                "total_incidents": session.scalar(
                    select(func.count()).select_from(StorageIncident)
                ),
                "active_incidents": session.scalar(
                    select(func.count())
                    .select_from(StorageIncident)
                    .where(StorageIncident.state != "RECOVERY_VERIFIED")
                ),
                "failed_jobs": session.scalar(
                    select(func.count()).select_from(BackupJob).where(BackupJob.status == "FAILED")
                ),
                "limit": limit,
                "observed_at": datetime.now(UTC).isoformat(),
                "continuous_monitoring": False,
            }

    def failed_jobs(self, limit=20):
        with self.sessions() as session:
            return [
                project(j)
                for j in session.scalars(
                    select(BackupJob)
                    .where(BackupJob.status == "FAILED")
                    .order_by(BackupJob.created_at.desc(), BackupJob.id)
                    .limit(limit)
                )
            ]

    def incident(self, incident_id, limit=40):
        with self.sessions() as session:
            # One consistent read snapshot on PostgreSQL, including bounded evidence.
            if session.bind.dialect.name == "postgresql":
                session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
            incident = session.get(StorageIncident, incident_id)
            if incident is None:
                raise SREError("STORAGE_INCIDENT_NOT_FOUND", 404)
            events = list(
                session.scalars(
                    select(StorageEvent)
                    .where(StorageEvent.incident_id == incident_id)
                    .order_by(StorageEvent.sequence.desc())
                    .limit(limit)
                )
            )
            events.reverse()
            attempts = session.scalars(
                select(StorageAttempt)
                .where(StorageAttempt.incident_id == incident_id)
                .order_by(StorageAttempt.number)
            ).all()
            job = session.get(BackupJob, incident.job_id)
            node = session.get(StorageNode, incident.node_id)
            identifiers = attempts[-1].evidence.get("job_ids", []) if attempts else []
            try:
                job_ids = (
                    [UUID(value) for value in identifiers]
                    if isinstance(identifiers, list) and len(identifiers) <= 10
                    else []
                )
            except (TypeError, ValueError, AttributeError):
                job_ids = []
            affected = (
                session.scalars(select(BackupJob).where(BackupJob.id.in_(job_ids[:10]))).all()
                if job_ids
                else []
            )
            executions, initial_executions = [], []
            if attempts and attempts[-1].evidence.get("execution_history_version") == 1:
                executions = session.scalars(
                    select(BackupExecution)
                    .where(BackupExecution.remediation_attempt_id == attempts[-1].id)
                    .limit(11)
                ).all()
                initial_executions = session.scalars(
                    select(BackupExecution)
                    .where(
                        BackupExecution.job_id.in_(job_ids[:10]), BackupExecution.kind == "INITIAL"
                    )
                    .limit(11)
                ).all()
            corroborated = verified_recovery(
                incident,
                job,
                affected,
                attempts,
                events,
                datetime.now(UTC),
                node.node_key,
                executions,
                initial_executions,
            )
            return {
                "recovery_evidence_status": "VERIFIED"
                if corroborated
                else ("INCONSISTENT" if incident.state == "RECOVERY_VERIFIED" else "NOT_VERIFIED"),
                "simulated": True,
                "policy_version": POLICY,
                "incident": project(incident),
                "node": project(node),
                "detection_job": project(job),
                "events": [project(e) for e in events],
                "events_truncated": bool(events and events[0].sequence > 1),
                "attempts": [
                    {
                        **project(a),
                        "recorded_recovery_verified": a.recovery_verified,
                        "recovery_verified": corroborated and a.id == attempts[-1].id,
                    }
                    for a in attempts
                ],
                "runbook": next((b for b in library() if b["id"] == incident.runbook_id), None),
                "recovery_verified": corroborated,
                "observed_at": datetime.now(UTC).isoformat(),
                "continuous_monitoring": False,
            }

    def runbook(self, runbook_id):
        book = next((b for b in library() if b["id"] == runbook_id), None)
        if book is None:
            raise SREError("STORAGE_RUNBOOK_NOT_FOUND", 404)
        return book

    def job_executions(self, job_id, limit=20, offset=0):
        with self.sessions() as session:
            if session.bind.dialect.name == "postgresql":
                session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
            if session.get(BackupJob, job_id) is None:
                raise SREError("STORAGE_BACKUP_JOB_NOT_FOUND", 404)
            total = session.scalar(
                select(func.count())
                .select_from(BackupExecution)
                .where(BackupExecution.job_id == job_id)
            )
            initial = session.scalar(
                select(BackupExecution.id).where(
                    BackupExecution.job_id == job_id, BackupExecution.kind == "INITIAL"
                )
            )
            rows = session.scalars(
                select(BackupExecution)
                .where(BackupExecution.job_id == job_id)
                .order_by(BackupExecution.execution_number)
                .limit(limit)
                .offset(offset)
            ).all()
            return {
                "job_id": str(job_id),
                "simulated": True,
                "initial_execution_recorded": initial is not None,
                "executions": [project(row) for row in rows],
                "total": total,
                "limit": limit,
                "offset": offset,
            }

    def active_counts(self):
        with self.sessions() as session:
            rows = session.execute(
                select(StorageIncident.state, func.count())
                .where(StorageIncident.state != "RECOVERY_VERIFIED")
                .group_by(StorageIncident.state)
            ).all()
            return dict(rows)
