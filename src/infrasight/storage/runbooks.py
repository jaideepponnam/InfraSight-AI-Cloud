"""Versioned allowlist shared by detection, remediation, API and Scout."""

from dataclasses import asdict, dataclass
from math import isfinite

NODE_KEYS = ("sim-storage-01", "sim-storage-02", "sim-storage-03")
FAILURES = ("CAPACITY", "NODE_UNREACHABLE", "CREDENTIALS_EXPIRED", "JOB_TIMEOUT", "INTEGRITY")
OUTCOMES = ("SUCCESS", "ACTION_FAILURE", "VERIFICATION_FAILURE")
STATES = (
    "DETECTED",
    "INVESTIGATING",
    "REMEDIATING",
    "VERIFYING",
    "RECOVERY_VERIFIED",
    "ESCALATION_REQUIRED",
)
MAX_ATTEMPTS = 3
POLICY = "storage-simulation-v1"


@dataclass(frozen=True)
class Runbook:
    id: str
    failure_category: str
    title: str
    action: str
    evidence: tuple[str, ...]
    steps: tuple[str, ...]
    verification: tuple[str, ...]
    escalation: str
    version: int = 1
    simulated: bool = True


RUNBOOKS = {
    category: Runbook(*values)
    for category, values in {
        "CAPACITY": (
            "storage-capacity-v1",
            "CAPACITY",
            "Simulated backup capacity exhausted",
            "simulate-capacity-release",
            ("capacity_used_percent", "backup_error_code"),
            (
                "Inspect recorded capacity evidence",
                "Simulate releasing disposable capacity",
                "Retry affected simulated backups",
            ),
            ("Capacity below 90%", "Backup retry completed", "Restore checksum matched"),
            "Escalate after three unsuccessful attempts; review retention with an operator.",
        ),
        "NODE_UNREACHABLE": (
            "storage-connectivity-v1",
            "NODE_UNREACHABLE",
            "Simulated storage node unreachable",
            "simulate-connectivity-restore",
            ("reachable", "backup_error_code"),
            (
                "Inspect simulated reachability",
                "Restore simulated connectivity",
                "Retry affected simulated backups",
            ),
            ("Node reachable", "Backup retry completed", "Restore checksum matched"),
            "Escalate after three unsuccessful attempts; request network investigation.",
        ),
        "CREDENTIALS_EXPIRED": (
            "storage-credentials-v1",
            "CREDENTIALS_EXPIRED",
            "Simulated backup authorization expired",
            "simulate-credential-refresh",
            ("credential_valid", "backup_error_code"),
            (
                "Inspect authorization validity flag",
                "Refresh simulated validity flag",
                "Retry affected simulated backups",
            ),
            ("Validity flag true", "Backup retry completed", "Restore checksum matched"),
            "Escalate after three unsuccessful attempts; request credential owner review.",
        ),
        "JOB_TIMEOUT": (
            "storage-timeout-v1",
            "JOB_TIMEOUT",
            "Simulated backup job timeout",
            "simulate-backup-retry",
            ("backup_elapsed_seconds", "backup_error_code"),
            (
                "Inspect bounded job timeout",
                "Reset simulated job runtime",
                "Retry affected simulated backups",
            ),
            ("Retry below timeout", "Backup retry completed", "Restore checksum matched"),
            "Escalate after three unsuccessful attempts; investigate scheduler capacity.",
        ),
        "INTEGRITY": (
            "storage-integrity-v1",
            "INTEGRITY",
            "Simulated restore checksum mismatch",
            "simulate-clean-backup",
            ("checksum_valid", "backup_error_code"),
            (
                "Inspect checksum mismatch",
                "Simulate rebuilding the disposable backup",
                "Retry affected simulated backups",
            ),
            ("New backup checksum valid", "Backup retry completed", "Restore checksum matched"),
            "Escalate after three unsuccessful attempts; preserve original evidence for review.",
        ),
    }.items()
}


def library():
    return [asdict(book) for book in RUNBOOKS.values()]


def snapshot(failure: str) -> dict:
    """Only fixed, invented evidence, never host telemetry or customer content."""
    return {
        "simulated": True,
        "capacity_used_percent": 99 if failure == "CAPACITY" else 45,
        "reachable": failure != "NODE_UNREACHABLE",
        "credential_valid": failure != "CREDENTIALS_EXPIRED",
        "backup_elapsed_seconds": 601 if failure == "JOB_TIMEOUT" else 12,
        "checksum_valid": failure != "INTEGRITY",
        "backup_error_code": failure,
    }


def verify(observation: dict, backup_status: str) -> dict[str, bool]:
    """Incomplete or invalid observations fail closed; no status flag alone establishes recovery."""

    def bounded_number(key, upper, inclusive=True):
        value = observation.get(key)
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and isfinite(value)
            and value >= 0
            and (value <= upper if inclusive else value < upper)
            and observation.get("simulated") is True
        )

    simulated = observation.get("simulated") is True
    return {
        "capacity_ok": bounded_number("capacity_used_percent", 90, inclusive=False),
        "node_reachable": simulated and observation.get("reachable") is True,
        "authorization_valid": simulated and observation.get("credential_valid") is True,
        "within_deadline": bounded_number("backup_elapsed_seconds", 600),
        "restore_checksum_matched": simulated and observation.get("checksum_valid") is True,
        "backup_completed": simulated and backup_status == "SUCCEEDED",
    }
