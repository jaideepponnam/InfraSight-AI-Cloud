"""Deterministic synchronous transactions: DB records only, no shell/network/storage SDK."""

from contextlib import contextmanager
from datetime import UTC, datetime
from time import perf_counter
from uuid import UUID, uuid4

import structlog
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import DBAPIError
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
from infrasight.storage.queries import project
from infrasight.storage.runbooks import (
    MAX_ATTEMPTS,
    NODE_KEYS,
    POLICY,
    RUNBOOKS,
    snapshot,
    verify,
)
from infrasight.storage.simulation import job_context, retry_execution, valid_job_context

logger = structlog.get_logger(__name__)


def utcnow():
    return datetime.now(UTC)


class StorageService:
    def __init__(self, engine, metrics=None):
        self.sessions = sessionmaker(engine, expire_on_commit=False)
        self.metrics = metrics

    @contextmanager
    def transaction(self):
        try:
            with self.sessions.begin() as session:
                yield session
        except DBAPIError as exc:
            if getattr(exc.orig, "sqlstate", None) in {"55P03", "40001", "40P01"}:
                raise SREError("STORAGE_OPERATION_BUSY", 409) from exc
            if getattr(exc.orig, "sqlstate", None) == "23505":
                raise SREError("STORAGE_CONCURRENT_CONFLICT", 409) from exc
            raise

    def initialize(self, session):
        for key in NODE_KEYS:
            values = dict(
                id=uuid4(),
                node_key=key,
                simulated=True,
                health="HEALTHY",
                observation=snapshot("NONE"),
                observed_at=utcnow(),
            )
            if session.bind.dialect.name == "postgresql":
                session.execute(
                    pg_insert(StorageNode)
                    .values(**values)
                    .on_conflict_do_nothing(index_elements=[StorageNode.node_key])
                )
            elif not session.scalar(select(StorageNode).where(StorageNode.node_key == key)):
                # SQLite is used only by isolated unit tests; runtime configuration requires PG.
                session.add(StorageNode(**values))
        session.flush()

    def event(self, session, incident, name, state, request_id, evidence):
        if name != "incident_created":
            incident.version += 1
        incident.state = state
        event = StorageEvent(
            id=uuid4(),
            incident_id=incident.id,
            sequence=incident.version,
            event_name=name,
            state=state,
            request_id=request_id,
            evidence={"simulated": True, **evidence},
            created_at=utcnow(),
        )
        session.add(event)
        return event

    def emit(self, name, incident, request_id, **fields):
        logger.info(
            name,
            request_id=str(request_id),
            incident_id=str(incident.id),
            storage_node_id=str(incident.node_id),
            backup_job_id=str(incident.job_id),
            failure_category=incident.failure_category,
            simulated=True,
            **fields,
        )

    def record_execution(self, session, job, request_id, attempt=None):
        specification = job.evidence.get("latest_execution", {})
        profile = job.evidence.get("backup_profile")
        record = BackupExecution(
            id=uuid4(),
            job_id=job.id,
            remediation_attempt_id=attempt.id if attempt else None,
            execution_number=attempt.number if attempt else 0,
            kind="RETRY" if attempt else "INITIAL",
            phase=specification.get("phase", "VERIFY"),
            simulated=True,
            status=job.status,
            backup_completed=attempt is not None,
            recovery_verified=attempt.recovery_verified if attempt else False,
            failure_category=attempt.failure_category if attempt else job.failure_category,
            planned_bytes=profile["planned_bytes"] if profile else None,
            bytes_transferred=specification.get("bytes_transferred") if profile else None,
            simulated_duration_seconds=specification.get(
                "duration_seconds", snapshot("NONE")["backup_elapsed_seconds"]
            ),
            request_id=request_id,
            started_at=attempt.started_at if attempt else job.created_at,
            finished_at=attempt.finished_at if attempt else job.updated_at,
        )
        session.add(record)
        job.evidence = {**job.evidence, "latest_execution_id": str(record.id)}
        if attempt is None:
            job.evidence = {
                **job.evidence,
                "initial_execution_id": str(record.id),
                "execution_history_version": 1,
            }
        return record

    def inject(self, body, request_id):
        with self.transaction() as session:
            if session.bind.dialect.name == "postgresql" and not session.scalar(
                text("SELECT pg_try_advisory_xact_lock(831904207)")
            ):
                raise SREError("STORAGE_OPERATION_BUSY", 409)
            self.initialize(session)
            node = session.scalar(
                select(StorageNode)
                .where(StorageNode.node_key == body.node_key)
                .with_for_update(nowait=True)
            )
            existing = session.scalar(
                select(BackupJob).where(BackupJob.idempotency_key == body.idempotency_key)
            )
            if existing:
                if (existing.node_id, existing.failure_category, existing.recovery_outcome) != (
                    node.id,
                    body.failure_category,
                    body.recovery_outcome,
                ):
                    raise SREError("STORAGE_IDEMPOTENCY_CONFLICT")
                record = session.get(StorageIncident, UUID(existing.evidence["incident_id"]))
                return {"job": project(existing), "incident": project(record), "replayed": True}
            # Keep the interview dataset bounded, including repeated public requests.
            count = session.scalar(select(func.count()).select_from(BackupJob))
            if count >= 500:
                raise SREError("STORAGE_DEMO_DATASET_LIMIT", 429)
            # One active failure family per node; evidence and action scope stay unambiguous.
            incident = session.scalar(
                select(StorageIncident).where(
                    StorageIncident.node_id == node.id,
                    StorageIncident.state != "RECOVERY_VERIFIED",
                )
            )
            if incident:
                prior = session.get(BackupJob, incident.job_id)
                if (incident.failure_category, prior.recovery_outcome) != (
                    body.failure_category,
                    body.recovery_outcome,
                ):
                    raise SREError("STORAGE_NODE_HAS_ACTIVE_INCIDENT")
                if incident.occurrences >= 10:
                    raise SREError("STORAGE_CORRELATION_LIMIT", 429)
            now = utcnow()
            evidence = snapshot(body.failure_category)
            job = BackupJob(
                id=uuid4(),
                node_id=node.id,
                idempotency_key=body.idempotency_key,
                simulated=True,
                failure_category=body.failure_category,
                recovery_outcome=body.recovery_outcome,
                status="PENDING",
                evidence={
                    **evidence,
                    **job_context(node.node_key, body.failure_category),
                    "state_history": ["PENDING"],
                },
                created_at=now,
                updated_at=now,
            )
            session.add(job)
            session.flush()
            # Persist the observed state progression as evidence even though execution is immediate.
            job.status = "FAILED"
            job.evidence = {**job.evidence, "state_history": ["PENDING", "RUNNING", "FAILED"]}
            node.health, node.observation, node.observed_at = "DEGRADED", evidence, now
            created = incident is None
            if created:
                incident = StorageIncident(
                    id=uuid4(),
                    node_id=node.id,
                    job_id=job.id,
                    fingerprint=f"{POLICY}:{node.node_key}:{body.failure_category}",
                    failure_category=body.failure_category,
                    runbook_id=RUNBOOKS[body.failure_category].id,
                    state="DETECTED",
                    attempt_count=0,
                    occurrences=1,
                    version=1,
                    detected_at=now,
                )
                session.add(incident)
                session.flush()
            else:
                incident.occurrences += 1
            job.evidence = {**job.evidence, "incident_id": str(incident.id)}
            execution = self.record_execution(session, job, request_id)
            event = self.event(
                session,
                incident,
                "incident_created" if created else "failure_correlated",
                incident.state,
                request_id,
                {
                    "backup_job_id": str(job.id),
                    "backup_execution_id": str(execution.id),
                    "observation": evidence,
                    "reason": "Simulated backup FAILED; correlate by node and failure category",
                    "runbook_id": incident.runbook_id,
                },
            )
            response = {"job": project(job), "incident": project(incident), "replayed": False}
        # Only publish operational logs/counters after the database commit.
        self.emit(
            "backup_failure_detected",
            incident,
            request_id,
            outcome="FAILED",
            detected_job_id=str(job.id),
            backup_execution_id=str(execution.id),
        )
        self.emit(event.event_name, incident, request_id, outcome=incident.state)
        self.emit(
            "runbook_selected",
            incident,
            request_id,
            runbook_id=incident.runbook_id,
            outcome="SELECTED",
        )
        if self.metrics:
            self.metrics.backup_failure(body.failure_category, created)
        return response

    def remediate(self, incident_id, body, request_id):
        started = perf_counter()
        with self.transaction() as session:
            # Always acquire node before incident, same lock order as injection.
            reference = session.get(StorageIncident, incident_id)
            if reference is None:
                raise SREError("STORAGE_INCIDENT_NOT_FOUND", 404)
            node = session.scalar(
                select(StorageNode)
                .where(StorageNode.id == reference.node_id)
                .with_for_update(nowait=True)
            )
            incident = session.scalar(
                select(StorageIncident)
                .where(StorageIncident.id == incident_id)
                .execution_options(populate_existing=True)
                .with_for_update(nowait=True)
            )
            previous = session.scalar(
                select(StorageAttempt).where(
                    StorageAttempt.incident_id == incident_id,
                    StorageAttempt.idempotency_key == body.idempotency_key,
                )
            )
            if previous:
                return {
                    "attempt": project(previous),
                    "incident": project(incident),
                    "replayed": True,
                }
            if incident.state == "RECOVERY_VERIFIED":
                raise SREError("STORAGE_ALREADY_RECOVERED")
            if incident.attempt_count >= MAX_ATTEMPTS:
                raise SREError("STORAGE_RETRY_LIMIT", 429)
            runbook = RUNBOOKS.get(incident.failure_category)
            if runbook is None or runbook.id != incident.runbook_id:
                raise SREError("STORAGE_RUNBOOK_NOT_APPROVED")
            jobs = session.scalars(
                select(BackupJob)
                .where(
                    BackupJob.node_id == node.id,
                    BackupJob.failure_category == incident.failure_category,
                    BackupJob.evidence["incident_id"].as_string() == str(incident.id),
                    BackupJob.status == "FAILED",
                )
                .order_by(BackupJob.created_at)
            ).all()
            detection_job = session.get(BackupJob, incident.job_id)
            if (
                not jobs
                or len(jobs) > 10
                or detection_job is None
                or detection_job.id not in {job.id for job in jobs}
                or detection_job.node_id != incident.node_id
                or detection_job.failure_category != incident.failure_category
                or detection_job.simulated is not True
                or any(job.simulated is not True for job in jobs)
                or any(
                    not valid_job_context(job.evidence, node.node_key, incident.failure_category)
                    for job in jobs
                )
            ):
                raise SREError("STORAGE_EVIDENCE_INCONSISTENT")
            outcome = detection_job.recovery_outcome
            attempt_id = uuid4()
            common = {"remediation_attempt_id": str(attempt_id), "runbook_id": runbook.id}
            self.event(
                session,
                incident,
                "investigation_started",
                "INVESTIGATING",
                request_id,
                {**common, "job_ids": [str(j.id) for j in jobs], "before": node.observation},
            )
            self.event(session, incident, "remediation_started", "REMEDIATING", request_id, common)
            incident.attempt_count += 1
            attempt_started = utcnow()
            applied = outcome != "ACTION_FAILURE"
            checks = {}
            if applied:
                after = snapshot("NONE")
                if outcome == "VERIFICATION_FAILURE":
                    # Action success alone must never resolve an incident.
                    after["checksum_valid"] = False
                node.observation, node.observed_at = after, utcnow()
                for job in jobs:
                    history = [*job.evidence["state_history"], "RETRYING", "SUCCEEDED"]
                    job.status, job.updated_at = "SUCCEEDED", utcnow()
                    job.evidence = {
                        **job.evidence,
                        "state_history": history,
                        "last_attempt_id": str(attempt_id),
                    }
                self.event(
                    session, incident, "verification_started", "VERIFYING", request_id, common
                )
                checks = verify(after, "SUCCEEDED")
            verified = applied and all(checks.values()) and bool(checks)
            failure = (
                None if verified else "ACTION_FAILURE" if not applied else "VERIFICATION_FAILURE"
            )
            if not verified:
                # An unverified backup remains failed for the operator and the next bounded retry.
                for job in jobs:
                    job.status, job.updated_at = "FAILED", utcnow()
                    job.evidence = {
                        **job.evidence,
                        "state_history": (
                            [*job.evidence["state_history"], "FAILED"]
                            if applied
                            else job.evidence["state_history"]
                        ),
                        "last_attempt_id": str(attempt_id),
                    }
            if applied:
                for job in jobs:
                    profile = job.evidence.get("backup_profile")
                    if profile is not None:
                        job.evidence = {
                            **job.evidence,
                            "latest_execution": retry_execution(profile, verified),
                        }
            target = (
                "RECOVERY_VERIFIED"
                if verified
                else (
                    "ESCALATION_REQUIRED"
                    if incident.attempt_count >= MAX_ATTEMPTS
                    else "INVESTIGATING"
                )
            )
            finished = utcnow()
            attempt = StorageAttempt(
                id=attempt_id,
                incident_id=incident.id,
                idempotency_key=body.idempotency_key,
                number=incident.attempt_count,
                action=runbook.action,
                status="SUCCEEDED" if verified else "FAILED",
                action_applied=applied,
                recovery_verified=verified,
                failure_category=failure,
                request_id=request_id,
                evidence={
                    "simulated": True,
                    "policy_version": POLICY,
                    "checks": checks,
                    "job_ids": [str(j.id) for j in jobs],
                    "before": events_before(session, incident.id),
                    "after": node.observation,
                },
                started_at=attempt_started,
                finished_at=finished,
            )
            session.add(attempt)
            session.flush()  # Execution rows reference the persisted attempt in this transaction.
            execution_ids = []
            if applied:
                execution_ids = [
                    str(self.record_execution(session, job, request_id, attempt).id) for job in jobs
                ]
            attempt.evidence = {
                **attempt.evidence,
                "execution_history_version": 1,
                "execution_record_ids": execution_ids,
            }
            common = {**common, "execution_record_ids": execution_ids}
            node.health = "HEALTHY" if verified else "DEGRADED"
            if verified:
                incident.resolved_at = finished
            self.event(
                session,
                incident,
                "recovery_verification",
                target,
                request_id,
                {**common, "checks": checks, "verified": verified, "failure_category": failure},
            )
            if target == "ESCALATION_REQUIRED":
                self.event(
                    session,
                    incident,
                    "escalation_required",
                    target,
                    request_id,
                    {**common, "reason": "Bounded retry limit exhausted"},
                )
            response = {
                "attempt": project(attempt),
                "incident": project(incident),
                "replayed": False,
            }
        duration = round((perf_counter() - started) * 1000, 3)
        # Timestamps reflect execution; emission waits for commit to avoid false success logs.
        self.emit(
            "remediation_started",
            incident,
            request_id,
            remediation_attempt_id=str(attempt.id),
            outcome="STARTED",
            operation_started_at=attempt.started_at.isoformat(),
        )
        self.emit(
            "remediation_completed",
            incident,
            request_id,
            remediation_attempt_id=str(attempt.id),
            outcome=attempt.status,
            remediation_failure_category=failure,
            backup_execution_ids=execution_ids,
            duration_ms=duration,
        )
        self.emit(
            "recovery_verification",
            incident,
            request_id,
            remediation_attempt_id=str(attempt.id),
            outcome="VERIFIED" if verified else "FAILED",
            remediation_failure_category=failure,
            checks=checks,
        )
        if incident.state == "ESCALATION_REQUIRED":
            self.emit(
                "escalation_required",
                incident,
                request_id,
                remediation_attempt_id=str(attempt.id),
                outcome="ESCALATION_REQUIRED",
            )
        if self.metrics:
            self.metrics.remediation(attempt.status, verified, duration / 1000)
        return response


def events_before(session, incident_id):
    event = session.scalar(
        select(StorageEvent)
        .where(
            StorageEvent.incident_id == incident_id,
            StorageEvent.event_name == "investigation_started",
        )
        .order_by(StorageEvent.sequence.desc())
        .limit(1)
    )
    return event.evidence["before"] if event else {}
