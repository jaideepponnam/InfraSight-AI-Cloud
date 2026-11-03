"""Corroborate historical simulated recovery from independent persisted audit records."""

from datetime import UTC
from uuid import UUID

from infrasight.storage.runbooks import MAX_ATTEMPTS, POLICY, RUNBOOKS, verify
from infrasight.storage.simulation import valid_job_context


def utc(value):
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def matching_checks(value, expected):
    """JSON numbers compare equal to Python booleans, but cannot verify recovery."""
    return (
        isinstance(value, dict)
        and value.keys() == expected.keys()
        and all(value[key] is expected[key] for key in expected)
    )


def verified_recovery(
    incident, job, jobs, attempts, events, now, node_key, executions=(), initial_executions=()
):
    """A status flag cannot establish recovery. Never infer present node health."""
    try:
        if incident.state != "RECOVERY_VERIFIED" or not attempts or not events:
            return False
        last = attempts[-1]
        book = RUNBOOKS.get(incident.failure_category)
        identifiers = last.evidence.get("job_ids")
        if not (
            book
            and book.id == incident.runbook_id
            and last.action == book.action
            and last.incident_id == incident.id
            and last.status == "SUCCEEDED"
            and last.action_applied is True
            and last.recovery_verified is True
            and last.failure_category is None
            and last.evidence.get("simulated") is True
            and last.evidence.get("policy_version") == POLICY
            and [a.number for a in attempts] == list(range(1, last.number + 1))
            and len(attempts) == incident.attempt_count == last.number
            and 1 <= last.number <= MAX_ATTEMPTS
            and incident.resolved_at is not None
            and utc(incident.detected_at)
            <= utc(last.started_at)
            <= utc(last.finished_at)
            <= utc(incident.resolved_at)
            <= now
            and job.id == incident.job_id
            and job.node_id == incident.node_id
            and isinstance(identifiers, list)
            and 1 <= len(identifiers) <= 10
            and len(set(identifiers)) == len(identifiers)
            and str(job.id) in identifiers
            and {str(j.id) for j in jobs} == set(identifiers)
        ):
            return False
        if not all(
            j.simulated is True
            and valid_job_context(j.evidence, node_key, incident.failure_category, recovered=True)
            and j.node_id == incident.node_id
            and j.status == "SUCCEEDED"
            and j.failure_category == incident.failure_category
            and j.evidence.get("incident_id") == str(incident.id)
            and j.evidence.get("last_attempt_id") == str(last.id)
            and utc(incident.detected_at)
            <= utc(j.created_at)
            <= utc(last.started_at)
            <= utc(j.updated_at)
            <= utc(last.finished_at)
            for j in jobs
        ):
            return False
        # Re-evaluate the stored post-action observation, rather than trusting saved booleans.
        expected = verify(last.evidence["after"], "SUCCEEDED")
        checks = last.evidence.get("checks")
        if not matching_checks(checks, expected) or not all(
            value is True for value in expected.values()
        ):
            return False
        event = events[-1]
        if not execution_records_match(jobs, last, event, executions, initial_executions):
            return False
        return (
            event.incident_id == incident.id
            and event.sequence == incident.version
            and event.event_name == "recovery_verification"
            and event.state == "RECOVERY_VERIFIED"
            and event.request_id == last.request_id
            and event.evidence.get("remediation_attempt_id") == str(last.id)
            and event.evidence.get("runbook_id") == book.id
            and event.evidence.get("verified") is True
            and matching_checks(event.evidence.get("checks"), expected)
            and utc(last.finished_at) <= utc(event.created_at) <= now
            and all(isinstance(UUID(value), UUID) for value in identifiers)
        )
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def execution_records_match(jobs, attempt, event, records, initial_records):
    version = attempt.evidence.get("execution_history_version")
    needs_records = version is not None or any(
        job.evidence.get("execution_history_version") is not None for job in jobs
    )
    if not needs_records:
        return True  # Historical attempts from before the execution-ledger migration.
    if type(version) is not int or version != 1:
        return False
    identifiers = attempt.evidence.get("execution_record_ids")
    if not (
        isinstance(identifiers, list)
        and len(identifiers) == len(jobs)
        and len(set(identifiers)) == len(identifiers)
        and {str(record.id) for record in records} == set(identifiers)
        and event.evidence.get("execution_record_ids") == identifiers
        and {record.job_id for record in records} == {job.id for job in jobs}
        and len(records) == len(jobs)
    ):
        return False
    by_job = {job.id: job for job in jobs}
    for record in records:
        job = by_job[record.job_id]
        profile = job.evidence.get("backup_profile")
        latest = job.evidence.get("latest_execution", {})
        if not (
            record.simulated is True
            and record.kind == "RETRY"
            and record.phase == "VERIFY"
            and record.execution_number == attempt.number
            and record.remediation_attempt_id == attempt.id
            and record.request_id == attempt.request_id
            and record.status == "SUCCEEDED"
            and record.backup_completed is True
            and record.recovery_verified is True
            and record.failure_category is None
            and job.evidence.get("latest_execution_id") == str(record.id)
            and utc(record.started_at) == utc(attempt.started_at)
            and utc(record.finished_at) == utc(attempt.finished_at)
            and record.planned_bytes == (profile["planned_bytes"] if profile else None)
            and record.bytes_transferred == (profile["planned_bytes"] if profile else None)
            and record.simulated_duration_seconds == latest.get("duration_seconds", 12)
        ):
            return False
    initial_by_job = {record.job_id: record for record in initial_records}
    for job in jobs:
        marker = job.evidence.get("execution_history_version")
        if marker is None:
            continue
        record = initial_by_job.get(job.id)
        initial = job.evidence.get("initial_execution", {})
        profile = job.evidence.get("backup_profile", {})
        if not (
            type(marker) is int
            and marker == 1
            and record is not None
            and str(record.id) == job.evidence.get("initial_execution_id")
            and record.kind == "INITIAL"
            and record.execution_number == 0
            and record.simulated is True
            and record.status == "FAILED"
            and record.remediation_attempt_id is None
            and record.backup_completed is False
            and record.recovery_verified is False
            and record.failure_category == job.failure_category
            and record.phase == initial.get("phase")
            and record.planned_bytes == profile.get("planned_bytes")
            and record.bytes_transferred == initial.get("bytes_transferred")
            and record.simulated_duration_seconds == initial.get("duration_seconds")
            and utc(record.started_at) == utc(job.created_at)
            and utc(record.started_at) <= utc(record.finished_at) <= utc(attempt.started_at)
        ):
            return False
    return True
