"""Invented backup policies and job progress. No filesystem, network or infrastructure access."""

from infrasight.storage.runbooks import FAILURES, NODE_KEYS, snapshot

GIB = 1024**3


def backup_profile(node_key):
    if node_key not in NODE_KEYS:
        raise ValueError("Unknown simulated node")
    index = NODE_KEYS.index(node_key)
    return {
        "simulated": True,
        "policy_id": f"sim-policy-{index + 1:02}",
        "dataset_id": f"simulated-dataset-{index + 1:02}",
        "backup_type": ("FULL", "INCREMENTAL", "FULL")[index],
        "schedule_interval_seconds": 86400,
        "retention_days": 7,
        "planned_bytes": (64, 16, 128)[index] * GIB,
        "timeout_seconds": 600,
    }


def job_context(node_key, failure):
    if failure not in FAILURES:
        raise ValueError("Unknown simulated failure")
    profile = backup_profile(node_key)
    phase, numerator, denominator = {
        "CAPACITY": ("TRANSFER", 9, 10),
        "NODE_UNREACHABLE": ("CONNECT", 0, 1),
        "CREDENTIALS_EXPIRED": ("AUTHORIZE", 0, 1),
        "JOB_TIMEOUT": ("TRANSFER", 1, 2),
        "INTEGRITY": ("VERIFY", 1, 1),
    }[failure]
    execution = {
        "simulated": True,
        "status": "FAILED",
        "phase": phase,
        "bytes_transferred": profile["planned_bytes"] * numerator // denominator,
        "duration_seconds": snapshot(failure)["backup_elapsed_seconds"],
        "backup_completed": False,
        "recovery_verified": False,
    }
    return {
        "backup_profile": profile,
        "initial_execution": dict(execution),
        "latest_execution": dict(execution),
    }


def retry_execution(profile, verified):
    return {
        "simulated": True,
        "status": "SUCCEEDED" if verified else "FAILED",
        "phase": "VERIFY",
        "bytes_transferred": profile["planned_bytes"],
        "duration_seconds": 12,
        "backup_completed": True,
        "recovery_verified": verified,
    }


def same_fields(actual, expected):
    return (
        isinstance(actual, dict)
        and actual.keys() == expected.keys()
        and all(
            type(actual[key]) is type(expected[key]) and actual[key] == expected[key]
            for key in expected
        )
    )


def valid_job_context(evidence, node_key, failure, *, recovered=False):
    """Accept legacy records; new simulation metadata must match the fixed scenario."""
    if not isinstance(evidence, dict):
        return False
    fields = {"backup_profile", "initial_execution", "latest_execution"}
    if not fields.intersection(evidence):
        return True
    try:
        expected = job_context(node_key, failure)
        if not same_fields(evidence.get("backup_profile"), expected["backup_profile"]):
            return False
        if not same_fields(evidence.get("initial_execution"), expected["initial_execution"]):
            return False
        latest = evidence.get("latest_execution")
        if recovered:
            return same_fields(latest, retry_execution(expected["backup_profile"], True))
        return same_fields(latest, expected["initial_execution"]) or same_fields(
            latest, retry_execution(expected["backup_profile"], False)
        )
    except (KeyError, TypeError, ValueError):
        return False
