// Captured from the real deterministic service against an isolated test database.
import type { StorageOverview, StorageDetail } from "../sre/storage";
export const storageOverview: StorageOverview = {
  "simulated": true,
  "policy_version": "storage-simulation-v1",
  "nodes": [
    {
      "id": "ba9b5198-1e4b-497d-8e07-de452e874ef5",
      "node_key": "sim-storage-01",
      "simulated": true,
      "health": "DEGRADED",
      "observation": {
        "simulated": true,
        "capacity_used_percent": 99,
        "reachable": true,
        "credential_valid": true,
        "backup_elapsed_seconds": 12,
        "checksum_valid": true,
        "backup_error_code": "CAPACITY"
      },
      "observed_at": "2026-10-31T01:45:41.119277+00:00"
    },
    {
      "id": "3d625bdb-9a71-4f16-8bc2-ee5b2f1fbd87",
      "node_key": "sim-storage-02",
      "simulated": true,
      "health": "HEALTHY",
      "observation": {
        "simulated": true,
        "capacity_used_percent": 45,
        "reachable": true,
        "credential_valid": true,
        "backup_elapsed_seconds": 12,
        "checksum_valid": true,
        "backup_error_code": "NONE"
      },
      "observed_at": "2026-10-31T01:45:41.111777+00:00"
    },
    {
      "id": "1772ced7-7651-4508-8b8d-d8d985fe852e",
      "node_key": "sim-storage-03",
      "simulated": true,
      "health": "HEALTHY",
      "observation": {
        "simulated": true,
        "capacity_used_percent": 45,
        "reachable": true,
        "credential_valid": true,
        "backup_elapsed_seconds": 12,
        "checksum_valid": true,
        "backup_error_code": "NONE"
      },
      "observed_at": "2026-10-31T01:45:41.113776+00:00"
    }
  ],
  "jobs": [
    {
      "id": "41003088-9e8e-4733-940f-e39bf3e2d4b3",
      "node_id": "ba9b5198-1e4b-497d-8e07-de452e874ef5",
      "simulated": true,
      "failure_category": "CAPACITY",
      "recovery_outcome": "SUCCESS",
      "status": "FAILED",
      "evidence": {
        "simulated": true,
        "capacity_used_percent": 99,
        "reachable": true,
        "credential_valid": true,
        "backup_elapsed_seconds": 12,
        "checksum_valid": true,
        "backup_error_code": "CAPACITY",
        "state_history": [
          "PENDING",
          "RUNNING",
          "FAILED"
        ],
        "incident_id": "b34c6569-d044-403e-ac76-554598d8b2ea"
      },
      "created_at": "2026-10-31T01:45:41.119277+00:00",
      "updated_at": "2026-10-31T01:45:41.119277+00:00"
    }
  ],
  "incidents": [
    {
      "id": "b34c6569-d044-403e-ac76-554598d8b2ea",
      "node_id": "ba9b5198-1e4b-497d-8e07-de452e874ef5",
      "job_id": "41003088-9e8e-4733-940f-e39bf3e2d4b3",
      "failure_category": "CAPACITY",
      "runbook_id": "storage-capacity-v1",
      "state": "DETECTED",
      "attempt_count": 0,
      "occurrences": 1,
      "version": 1,
      "detected_at": "2026-10-31T01:45:41.119277+00:00",
      "resolved_at": null
    }
  ],
  "runbooks": [
    {
      "id": "storage-capacity-v1",
      "failure_category": "CAPACITY",
      "title": "Simulated backup capacity exhausted",
      "action": "simulate-capacity-release",
      "evidence": [
        "capacity_used_percent",
        "backup_error_code"
      ],
      "steps": [
        "Inspect recorded capacity evidence",
        "Simulate releasing disposable capacity",
        "Retry affected simulated backups"
      ],
      "verification": [
        "Capacity below 90%",
        "Backup retry completed",
        "Restore checksum matched"
      ],
      "escalation": "Escalate after three unsuccessful attempts; review retention with an operator.",
      "version": 1,
      "simulated": true
    },
    {
      "id": "storage-connectivity-v1",
      "failure_category": "NODE_UNREACHABLE",
      "title": "Simulated storage node unreachable",
      "action": "simulate-connectivity-restore",
      "evidence": [
        "reachable",
        "backup_error_code"
      ],
      "steps": [
        "Inspect simulated reachability",
        "Restore simulated connectivity",
        "Retry affected simulated backups"
      ],
      "verification": [
        "Node reachable",
        "Backup retry completed",
        "Restore checksum matched"
      ],
      "escalation": "Escalate after three unsuccessful attempts; request network investigation.",
      "version": 1,
      "simulated": true
    },
    {
      "id": "storage-credentials-v1",
      "failure_category": "CREDENTIALS_EXPIRED",
      "title": "Simulated backup authorization expired",
      "action": "simulate-credential-refresh",
      "evidence": [
        "credential_valid",
        "backup_error_code"
      ],
      "steps": [
        "Inspect authorization validity flag",
        "Refresh simulated validity flag",
        "Retry affected simulated backups"
      ],
      "verification": [
        "Validity flag true",
        "Backup retry completed",
        "Restore checksum matched"
      ],
      "escalation": "Escalate after three unsuccessful attempts; request credential owner review.",
      "version": 1,
      "simulated": true
    },
    {
      "id": "storage-timeout-v1",
      "failure_category": "JOB_TIMEOUT",
      "title": "Simulated backup job timeout",
      "action": "simulate-backup-retry",
      "evidence": [
        "backup_elapsed_seconds",
        "backup_error_code"
      ],
      "steps": [
        "Inspect bounded job timeout",
        "Reset simulated job runtime",
        "Retry affected simulated backups"
      ],
      "verification": [
        "Retry below timeout",
        "Backup retry completed",
        "Restore checksum matched"
      ],
      "escalation": "Escalate after three unsuccessful attempts; investigate scheduler capacity.",
      "version": 1,
      "simulated": true
    },
    {
      "id": "storage-integrity-v1",
      "failure_category": "INTEGRITY",
      "title": "Simulated restore checksum mismatch",
      "action": "simulate-clean-backup",
      "evidence": [
        "checksum_valid",
        "backup_error_code"
      ],
      "steps": [
        "Inspect checksum mismatch",
        "Simulate rebuilding the disposable backup",
        "Retry affected simulated backups"
      ],
      "verification": [
        "New backup checksum valid",
        "Backup retry completed",
        "Restore checksum matched"
      ],
      "escalation": "Escalate after three unsuccessful attempts; preserve original evidence for review.",
      "version": 1,
      "simulated": true
    }
  ],
  "total_jobs": 1,
  "total_incidents": 1,
  "active_incidents": 1,
  "failed_jobs": 1,
  "limit": 20,
  "observed_at": "2026-10-31T01:45:41.129788+00:00",
  "continuous_monitoring": false,
  "local_controls_enabled": true,
  "active_incident_records": [
    {
      "id": "b34c6569-d044-403e-ac76-554598d8b2ea",
      "node_id": "ba9b5198-1e4b-497d-8e07-de452e874ef5",
      "job_id": "41003088-9e8e-4733-940f-e39bf3e2d4b3",
      "failure_category": "CAPACITY",
      "runbook_id": "storage-capacity-v1",
      "state": "DETECTED",
      "attempt_count": 0,
      "occurrences": 1,
      "version": 1,
      "detected_at": "2026-10-31T01:45:41.119277+00:00",
      "resolved_at": null
    }
  ],
  "failed_job_records": [
    {
      "id": "41003088-9e8e-4733-940f-e39bf3e2d4b3",
      "node_id": "ba9b5198-1e4b-497d-8e07-de452e874ef5",
      "simulated": true,
      "failure_category": "CAPACITY",
      "recovery_outcome": "SUCCESS",
      "status": "FAILED",
      "evidence": {
        "simulated": true,
        "capacity_used_percent": 99,
        "reachable": true,
        "credential_valid": true,
        "backup_elapsed_seconds": 12,
        "checksum_valid": true,
        "backup_error_code": "CAPACITY",
        "state_history": [
          "PENDING",
          "RUNNING",
          "FAILED"
        ],
        "incident_id": "b34c6569-d044-403e-ac76-554598d8b2ea"
      },
      "created_at": "2026-10-31T01:45:41.119277+00:00",
      "updated_at": "2026-10-31T01:45:41.119277+00:00"
    }
  ]
};
export const storageDetected: StorageDetail = {
  "simulated": true,
  "policy_version": "storage-simulation-v1",
  "incident": {
    "id": "b34c6569-d044-403e-ac76-554598d8b2ea",
    "node_id": "ba9b5198-1e4b-497d-8e07-de452e874ef5",
    "job_id": "41003088-9e8e-4733-940f-e39bf3e2d4b3",
    "failure_category": "CAPACITY",
    "runbook_id": "storage-capacity-v1",
    "state": "DETECTED",
    "attempt_count": 0,
    "occurrences": 1,
    "version": 1,
    "detected_at": "2026-10-31T01:45:41.119277+00:00",
    "resolved_at": null
  },
  "node": {
    "id": "ba9b5198-1e4b-497d-8e07-de452e874ef5",
    "node_key": "sim-storage-01",
    "simulated": true,
    "health": "DEGRADED",
    "observation": {
      "simulated": true,
      "capacity_used_percent": 99,
      "reachable": true,
      "credential_valid": true,
      "backup_elapsed_seconds": 12,
      "checksum_valid": true,
      "backup_error_code": "CAPACITY"
    },
    "observed_at": "2026-10-31T01:45:41.119277+00:00"
  },
  "detection_job": {
    "id": "41003088-9e8e-4733-940f-e39bf3e2d4b3",
    "node_id": "ba9b5198-1e4b-497d-8e07-de452e874ef5",
    "simulated": true,
    "failure_category": "CAPACITY",
    "recovery_outcome": "SUCCESS",
    "status": "FAILED",
    "evidence": {
      "simulated": true,
      "capacity_used_percent": 99,
      "reachable": true,
      "credential_valid": true,
      "backup_elapsed_seconds": 12,
      "checksum_valid": true,
      "backup_error_code": "CAPACITY",
      "state_history": [
        "PENDING",
        "RUNNING",
        "FAILED"
      ],
      "incident_id": "b34c6569-d044-403e-ac76-554598d8b2ea"
    },
    "created_at": "2026-10-31T01:45:41.119277+00:00",
    "updated_at": "2026-10-31T01:45:41.119277+00:00"
  },
  "events": [
    {
      "id": "a3cab90d-7c08-49d7-8d5f-a0d6dde3500a",
      "incident_id": "b34c6569-d044-403e-ac76-554598d8b2ea",
      "sequence": 1,
      "event_name": "incident_created",
      "state": "DETECTED",
      "request_id": "29376688-331c-4d10-87f2-859a3780dd48",
      "evidence": {
        "simulated": true,
        "backup_job_id": "41003088-9e8e-4733-940f-e39bf3e2d4b3",
        "observation": {
          "simulated": true,
          "capacity_used_percent": 99,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": true,
          "backup_error_code": "CAPACITY"
        },
        "reason": "Simulated backup FAILED; correlate by node and failure category",
        "runbook_id": "storage-capacity-v1"
      },
      "created_at": "2026-10-31T01:45:41.123284+00:00"
    }
  ],
  "events_truncated": false,
  "attempts": [],
  "runbook": {
    "id": "storage-capacity-v1",
    "failure_category": "CAPACITY",
    "title": "Simulated backup capacity exhausted",
    "action": "simulate-capacity-release",
    "evidence": [
      "capacity_used_percent",
      "backup_error_code"
    ],
    "steps": [
      "Inspect recorded capacity evidence",
      "Simulate releasing disposable capacity",
      "Retry affected simulated backups"
    ],
    "verification": [
      "Capacity below 90%",
      "Backup retry completed",
      "Restore checksum matched"
    ],
    "escalation": "Escalate after three unsuccessful attempts; review retention with an operator.",
    "version": 1,
    "simulated": true
  },
  "recovery_verified": false,
  "observed_at": "2026-10-31T01:45:41.135799+00:00",
  "continuous_monitoring": false,
  "recovery_evidence_status": "NOT_VERIFIED"
};
export const storageRecovered: StorageDetail = {
  "simulated": true,
  "policy_version": "storage-simulation-v1",
  "incident": {
    "id": "b34c6569-d044-403e-ac76-554598d8b2ea",
    "node_id": "ba9b5198-1e4b-497d-8e07-de452e874ef5",
    "job_id": "41003088-9e8e-4733-940f-e39bf3e2d4b3",
    "failure_category": "CAPACITY",
    "runbook_id": "storage-capacity-v1",
    "state": "RECOVERY_VERIFIED",
    "attempt_count": 1,
    "occurrences": 1,
    "version": 5,
    "detected_at": "2026-10-31T01:45:41.119277+00:00",
    "resolved_at": "2026-10-31T01:45:41.140311+00:00"
  },
  "node": {
    "id": "ba9b5198-1e4b-497d-8e07-de452e874ef5",
    "node_key": "sim-storage-01",
    "simulated": true,
    "health": "HEALTHY",
    "observation": {
      "simulated": true,
      "capacity_used_percent": 45,
      "reachable": true,
      "credential_valid": true,
      "backup_elapsed_seconds": 12,
      "checksum_valid": true,
      "backup_error_code": "NONE"
    },
    "observed_at": "2026-10-31T01:45:41.140311+00:00"
  },
  "detection_job": {
    "id": "41003088-9e8e-4733-940f-e39bf3e2d4b3",
    "node_id": "ba9b5198-1e4b-497d-8e07-de452e874ef5",
    "simulated": true,
    "failure_category": "CAPACITY",
    "recovery_outcome": "SUCCESS",
    "status": "SUCCEEDED",
    "evidence": {
      "simulated": true,
      "capacity_used_percent": 99,
      "reachable": true,
      "credential_valid": true,
      "backup_elapsed_seconds": 12,
      "checksum_valid": true,
      "backup_error_code": "CAPACITY",
      "state_history": [
        "PENDING",
        "RUNNING",
        "FAILED",
        "RETRYING",
        "SUCCEEDED"
      ],
      "incident_id": "b34c6569-d044-403e-ac76-554598d8b2ea",
      "last_attempt_id": "2c154b12-2f02-450b-8d87-ca24fef3451a"
    },
    "created_at": "2026-10-31T01:45:41.119277+00:00",
    "updated_at": "2026-10-31T01:45:41.140311+00:00"
  },
  "events": [
    {
      "id": "a3cab90d-7c08-49d7-8d5f-a0d6dde3500a",
      "incident_id": "b34c6569-d044-403e-ac76-554598d8b2ea",
      "sequence": 1,
      "event_name": "incident_created",
      "state": "DETECTED",
      "request_id": "29376688-331c-4d10-87f2-859a3780dd48",
      "evidence": {
        "simulated": true,
        "backup_job_id": "41003088-9e8e-4733-940f-e39bf3e2d4b3",
        "observation": {
          "simulated": true,
          "capacity_used_percent": 99,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": true,
          "backup_error_code": "CAPACITY"
        },
        "reason": "Simulated backup FAILED; correlate by node and failure category",
        "runbook_id": "storage-capacity-v1"
      },
      "created_at": "2026-10-31T01:45:41.123284+00:00"
    },
    {
      "id": "57ded299-78da-47c5-b0b3-534cea4635c8",
      "incident_id": "b34c6569-d044-403e-ac76-554598d8b2ea",
      "sequence": 2,
      "event_name": "investigation_started",
      "state": "INVESTIGATING",
      "request_id": "a73cbb18-df8a-4478-965a-d3c2d2855da6",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "2c154b12-2f02-450b-8d87-ca24fef3451a",
        "runbook_id": "storage-capacity-v1",
        "job_ids": [
          "41003088-9e8e-4733-940f-e39bf3e2d4b3"
        ],
        "before": {
          "simulated": true,
          "capacity_used_percent": 99,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": true,
          "backup_error_code": "CAPACITY"
        }
      },
      "created_at": "2026-10-31T01:45:41.140311+00:00"
    },
    {
      "id": "956f5df8-fdf2-429a-a7f8-62afca82ff76",
      "incident_id": "b34c6569-d044-403e-ac76-554598d8b2ea",
      "sequence": 3,
      "event_name": "remediation_started",
      "state": "REMEDIATING",
      "request_id": "a73cbb18-df8a-4478-965a-d3c2d2855da6",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "2c154b12-2f02-450b-8d87-ca24fef3451a",
        "runbook_id": "storage-capacity-v1"
      },
      "created_at": "2026-10-31T01:45:41.140311+00:00"
    },
    {
      "id": "9318a5a5-7bf5-4e4e-b533-059a2dd42fd9",
      "incident_id": "b34c6569-d044-403e-ac76-554598d8b2ea",
      "sequence": 4,
      "event_name": "verification_started",
      "state": "VERIFYING",
      "request_id": "a73cbb18-df8a-4478-965a-d3c2d2855da6",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "2c154b12-2f02-450b-8d87-ca24fef3451a",
        "runbook_id": "storage-capacity-v1"
      },
      "created_at": "2026-10-31T01:45:41.140311+00:00"
    },
    {
      "id": "032d8e71-1a87-499e-983c-c28b441c2518",
      "incident_id": "b34c6569-d044-403e-ac76-554598d8b2ea",
      "sequence": 5,
      "event_name": "recovery_verification",
      "state": "RECOVERY_VERIFIED",
      "request_id": "a73cbb18-df8a-4478-965a-d3c2d2855da6",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "2c154b12-2f02-450b-8d87-ca24fef3451a",
        "runbook_id": "storage-capacity-v1",
        "checks": {
          "capacity_ok": true,
          "node_reachable": true,
          "authorization_valid": true,
          "within_deadline": true,
          "restore_checksum_matched": true,
          "backup_completed": true
        },
        "verified": true,
        "failure_category": null
      },
      "created_at": "2026-10-31T01:45:41.144317+00:00"
    }
  ],
  "events_truncated": false,
  "attempts": [
    {
      "id": "2c154b12-2f02-450b-8d87-ca24fef3451a",
      "incident_id": "b34c6569-d044-403e-ac76-554598d8b2ea",
      "number": 1,
      "action": "simulate-capacity-release",
      "status": "SUCCEEDED",
      "action_applied": true,
      "recovery_verified": true,
      "failure_category": null,
      "evidence": {
        "simulated": true,
        "policy_version": "storage-simulation-v1",
        "checks": {
          "capacity_ok": true,
          "node_reachable": true,
          "authorization_valid": true,
          "within_deadline": true,
          "restore_checksum_matched": true,
          "backup_completed": true
        },
        "job_ids": [
          "41003088-9e8e-4733-940f-e39bf3e2d4b3"
        ],
        "before": {
          "simulated": true,
          "capacity_used_percent": 99,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": true,
          "backup_error_code": "CAPACITY"
        },
        "after": {
          "simulated": true,
          "capacity_used_percent": 45,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": true,
          "backup_error_code": "NONE"
        }
      },
      "request_id": "a73cbb18-df8a-4478-965a-d3c2d2855da6",
      "started_at": "2026-10-31T01:45:41.140311+00:00",
      "finished_at": "2026-10-31T01:45:41.140311+00:00"
    }
  ],
  "runbook": {
    "id": "storage-capacity-v1",
    "failure_category": "CAPACITY",
    "title": "Simulated backup capacity exhausted",
    "action": "simulate-capacity-release",
    "evidence": [
      "capacity_used_percent",
      "backup_error_code"
    ],
    "steps": [
      "Inspect recorded capacity evidence",
      "Simulate releasing disposable capacity",
      "Retry affected simulated backups"
    ],
    "verification": [
      "Capacity below 90%",
      "Backup retry completed",
      "Restore checksum matched"
    ],
    "escalation": "Escalate after three unsuccessful attempts; review retention with an operator.",
    "version": 1,
    "simulated": true
  },
  "recovery_verified": true,
  "observed_at": "2026-10-31T01:45:41.148317+00:00",
  "continuous_monitoring": false,
  "recovery_evidence_status": "VERIFIED"
};
export const storageFinal: StorageOverview = {
  "simulated": true,
  "policy_version": "storage-simulation-v1",
  "nodes": [
    {
      "id": "ba9b5198-1e4b-497d-8e07-de452e874ef5",
      "node_key": "sim-storage-01",
      "simulated": true,
      "health": "HEALTHY",
      "observation": {
        "simulated": true,
        "capacity_used_percent": 45,
        "reachable": true,
        "credential_valid": true,
        "backup_elapsed_seconds": 12,
        "checksum_valid": true,
        "backup_error_code": "NONE"
      },
      "observed_at": "2026-10-31T01:45:41.140311+00:00"
    },
    {
      "id": "3d625bdb-9a71-4f16-8bc2-ee5b2f1fbd87",
      "node_key": "sim-storage-02",
      "simulated": true,
      "health": "HEALTHY",
      "observation": {
        "simulated": true,
        "capacity_used_percent": 45,
        "reachable": true,
        "credential_valid": true,
        "backup_elapsed_seconds": 12,
        "checksum_valid": true,
        "backup_error_code": "NONE"
      },
      "observed_at": "2026-10-31T01:45:41.111777+00:00"
    },
    {
      "id": "1772ced7-7651-4508-8b8d-d8d985fe852e",
      "node_key": "sim-storage-03",
      "simulated": true,
      "health": "HEALTHY",
      "observation": {
        "simulated": true,
        "capacity_used_percent": 45,
        "reachable": true,
        "credential_valid": true,
        "backup_elapsed_seconds": 12,
        "checksum_valid": true,
        "backup_error_code": "NONE"
      },
      "observed_at": "2026-10-31T01:45:41.113776+00:00"
    }
  ],
  "jobs": [
    {
      "id": "41003088-9e8e-4733-940f-e39bf3e2d4b3",
      "node_id": "ba9b5198-1e4b-497d-8e07-de452e874ef5",
      "simulated": true,
      "failure_category": "CAPACITY",
      "recovery_outcome": "SUCCESS",
      "status": "SUCCEEDED",
      "evidence": {
        "simulated": true,
        "capacity_used_percent": 99,
        "reachable": true,
        "credential_valid": true,
        "backup_elapsed_seconds": 12,
        "checksum_valid": true,
        "backup_error_code": "CAPACITY",
        "state_history": [
          "PENDING",
          "RUNNING",
          "FAILED",
          "RETRYING",
          "SUCCEEDED"
        ],
        "incident_id": "b34c6569-d044-403e-ac76-554598d8b2ea",
        "last_attempt_id": "2c154b12-2f02-450b-8d87-ca24fef3451a"
      },
      "created_at": "2026-10-31T01:45:41.119277+00:00",
      "updated_at": "2026-10-31T01:45:41.140311+00:00"
    }
  ],
  "incidents": [
    {
      "id": "b34c6569-d044-403e-ac76-554598d8b2ea",
      "node_id": "ba9b5198-1e4b-497d-8e07-de452e874ef5",
      "job_id": "41003088-9e8e-4733-940f-e39bf3e2d4b3",
      "failure_category": "CAPACITY",
      "runbook_id": "storage-capacity-v1",
      "state": "RECOVERY_VERIFIED",
      "attempt_count": 1,
      "occurrences": 1,
      "version": 5,
      "detected_at": "2026-10-31T01:45:41.119277+00:00",
      "resolved_at": "2026-10-31T01:45:41.140311+00:00"
    }
  ],
  "runbooks": [
    {
      "id": "storage-capacity-v1",
      "failure_category": "CAPACITY",
      "title": "Simulated backup capacity exhausted",
      "action": "simulate-capacity-release",
      "evidence": [
        "capacity_used_percent",
        "backup_error_code"
      ],
      "steps": [
        "Inspect recorded capacity evidence",
        "Simulate releasing disposable capacity",
        "Retry affected simulated backups"
      ],
      "verification": [
        "Capacity below 90%",
        "Backup retry completed",
        "Restore checksum matched"
      ],
      "escalation": "Escalate after three unsuccessful attempts; review retention with an operator.",
      "version": 1,
      "simulated": true
    },
    {
      "id": "storage-connectivity-v1",
      "failure_category": "NODE_UNREACHABLE",
      "title": "Simulated storage node unreachable",
      "action": "simulate-connectivity-restore",
      "evidence": [
        "reachable",
        "backup_error_code"
      ],
      "steps": [
        "Inspect simulated reachability",
        "Restore simulated connectivity",
        "Retry affected simulated backups"
      ],
      "verification": [
        "Node reachable",
        "Backup retry completed",
        "Restore checksum matched"
      ],
      "escalation": "Escalate after three unsuccessful attempts; request network investigation.",
      "version": 1,
      "simulated": true
    },
    {
      "id": "storage-credentials-v1",
      "failure_category": "CREDENTIALS_EXPIRED",
      "title": "Simulated backup authorization expired",
      "action": "simulate-credential-refresh",
      "evidence": [
        "credential_valid",
        "backup_error_code"
      ],
      "steps": [
        "Inspect authorization validity flag",
        "Refresh simulated validity flag",
        "Retry affected simulated backups"
      ],
      "verification": [
        "Validity flag true",
        "Backup retry completed",
        "Restore checksum matched"
      ],
      "escalation": "Escalate after three unsuccessful attempts; request credential owner review.",
      "version": 1,
      "simulated": true
    },
    {
      "id": "storage-timeout-v1",
      "failure_category": "JOB_TIMEOUT",
      "title": "Simulated backup job timeout",
      "action": "simulate-backup-retry",
      "evidence": [
        "backup_elapsed_seconds",
        "backup_error_code"
      ],
      "steps": [
        "Inspect bounded job timeout",
        "Reset simulated job runtime",
        "Retry affected simulated backups"
      ],
      "verification": [
        "Retry below timeout",
        "Backup retry completed",
        "Restore checksum matched"
      ],
      "escalation": "Escalate after three unsuccessful attempts; investigate scheduler capacity.",
      "version": 1,
      "simulated": true
    },
    {
      "id": "storage-integrity-v1",
      "failure_category": "INTEGRITY",
      "title": "Simulated restore checksum mismatch",
      "action": "simulate-clean-backup",
      "evidence": [
        "checksum_valid",
        "backup_error_code"
      ],
      "steps": [
        "Inspect checksum mismatch",
        "Simulate rebuilding the disposable backup",
        "Retry affected simulated backups"
      ],
      "verification": [
        "New backup checksum valid",
        "Backup retry completed",
        "Restore checksum matched"
      ],
      "escalation": "Escalate after three unsuccessful attempts; preserve original evidence for review.",
      "version": 1,
      "simulated": true
    }
  ],
  "total_jobs": 1,
  "total_incidents": 1,
  "active_incidents": 0,
  "failed_jobs": 0,
  "limit": 20,
  "observed_at": "2026-10-31T01:45:41.151515+00:00",
  "continuous_monitoring": false,
  "local_controls_enabled": true,
  "active_incident_records": [],
  "failed_job_records": []
};
export const storageEscalated: StorageDetail = {
  "simulated": true,
  "policy_version": "storage-simulation-v1",
  "incident": {
    "id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
    "node_id": "3d625bdb-9a71-4f16-8bc2-ee5b2f1fbd87",
    "job_id": "13cadbfe-41d6-4014-afe2-4093a934d99b",
    "failure_category": "INTEGRITY",
    "runbook_id": "storage-integrity-v1",
    "state": "ESCALATION_REQUIRED",
    "attempt_count": 3,
    "occurrences": 1,
    "version": 14,
    "detected_at": "2026-10-31T01:45:41.153528+00:00",
    "resolved_at": null
  },
  "node": {
    "id": "3d625bdb-9a71-4f16-8bc2-ee5b2f1fbd87",
    "node_key": "sim-storage-02",
    "simulated": true,
    "health": "DEGRADED",
    "observation": {
      "simulated": true,
      "capacity_used_percent": 45,
      "reachable": true,
      "credential_valid": true,
      "backup_elapsed_seconds": 12,
      "checksum_valid": false,
      "backup_error_code": "NONE"
    },
    "observed_at": "2026-10-31T01:45:41.167082+00:00"
  },
  "detection_job": {
    "id": "13cadbfe-41d6-4014-afe2-4093a934d99b",
    "node_id": "3d625bdb-9a71-4f16-8bc2-ee5b2f1fbd87",
    "simulated": true,
    "failure_category": "INTEGRITY",
    "recovery_outcome": "VERIFICATION_FAILURE",
    "status": "FAILED",
    "evidence": {
      "simulated": true,
      "capacity_used_percent": 45,
      "reachable": true,
      "credential_valid": true,
      "backup_elapsed_seconds": 12,
      "checksum_valid": false,
      "backup_error_code": "INTEGRITY",
      "state_history": [
        "PENDING",
        "RUNNING",
        "FAILED",
        "RETRYING",
        "SUCCEEDED",
        "FAILED",
        "RETRYING",
        "SUCCEEDED",
        "FAILED",
        "RETRYING",
        "SUCCEEDED",
        "FAILED"
      ],
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "last_attempt_id": "6e908737-79e5-4f8b-9e7b-4d0f5366f6d5"
    },
    "created_at": "2026-10-31T01:45:41.153528+00:00",
    "updated_at": "2026-10-31T01:45:41.167082+00:00"
  },
  "events": [
    {
      "id": "7af936af-cec8-4ce2-9947-66fad5687d68",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "sequence": 1,
      "event_name": "incident_created",
      "state": "DETECTED",
      "request_id": "d741e51d-0f6d-4b44-88d5-5b6440759a36",
      "evidence": {
        "simulated": true,
        "backup_job_id": "13cadbfe-41d6-4014-afe2-4093a934d99b",
        "observation": {
          "simulated": true,
          "capacity_used_percent": 45,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": false,
          "backup_error_code": "INTEGRITY"
        },
        "reason": "Simulated backup FAILED; correlate by node and failure category",
        "runbook_id": "storage-integrity-v1"
      },
      "created_at": "2026-10-31T01:45:41.154541+00:00"
    },
    {
      "id": "6283c9d0-d73b-4ca3-8af4-8e730f4a63b7",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "sequence": 2,
      "event_name": "investigation_started",
      "state": "INVESTIGATING",
      "request_id": "d68108b7-57de-4a33-84ce-6f919de105be",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "7a033089-14db-43ab-912a-a715836a4536",
        "runbook_id": "storage-integrity-v1",
        "job_ids": [
          "13cadbfe-41d6-4014-afe2-4093a934d99b"
        ],
        "before": {
          "simulated": true,
          "capacity_used_percent": 45,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": false,
          "backup_error_code": "INTEGRITY"
        }
      },
      "created_at": "2026-10-31T01:45:41.156514+00:00"
    },
    {
      "id": "e0a8c3dc-4ac5-4335-8b33-453703cf8381",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "sequence": 3,
      "event_name": "remediation_started",
      "state": "REMEDIATING",
      "request_id": "d68108b7-57de-4a33-84ce-6f919de105be",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "7a033089-14db-43ab-912a-a715836a4536",
        "runbook_id": "storage-integrity-v1"
      },
      "created_at": "2026-10-31T01:45:41.157515+00:00"
    },
    {
      "id": "f494730c-c7ae-4fd4-9d46-34940512cf74",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "sequence": 4,
      "event_name": "verification_started",
      "state": "VERIFYING",
      "request_id": "d68108b7-57de-4a33-84ce-6f919de105be",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "7a033089-14db-43ab-912a-a715836a4536",
        "runbook_id": "storage-integrity-v1"
      },
      "created_at": "2026-10-31T01:45:41.157515+00:00"
    },
    {
      "id": "81c7dcd2-20c7-4f66-a310-2119f15a39ea",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "sequence": 5,
      "event_name": "recovery_verification",
      "state": "INVESTIGATING",
      "request_id": "d68108b7-57de-4a33-84ce-6f919de105be",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "7a033089-14db-43ab-912a-a715836a4536",
        "runbook_id": "storage-integrity-v1",
        "checks": {
          "capacity_ok": true,
          "node_reachable": true,
          "authorization_valid": true,
          "within_deadline": true,
          "restore_checksum_matched": false,
          "backup_completed": true
        },
        "verified": false,
        "failure_category": "VERIFICATION_FAILURE"
      },
      "created_at": "2026-10-31T01:45:41.159536+00:00"
    },
    {
      "id": "f96e0d2d-52b4-4d16-825e-84fc639e8e32",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "sequence": 6,
      "event_name": "investigation_started",
      "state": "INVESTIGATING",
      "request_id": "80612fa4-06ff-4b7e-91c4-bad4503a4e10",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "accb1742-2c09-4424-a19f-8ee103927f2f",
        "runbook_id": "storage-integrity-v1",
        "job_ids": [
          "13cadbfe-41d6-4014-afe2-4093a934d99b"
        ],
        "before": {
          "simulated": true,
          "capacity_used_percent": 45,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": false,
          "backup_error_code": "NONE"
        }
      },
      "created_at": "2026-10-31T01:45:41.162011+00:00"
    },
    {
      "id": "022ab379-b620-493e-b2c7-fee44758c907",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "sequence": 7,
      "event_name": "remediation_started",
      "state": "REMEDIATING",
      "request_id": "80612fa4-06ff-4b7e-91c4-bad4503a4e10",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "accb1742-2c09-4424-a19f-8ee103927f2f",
        "runbook_id": "storage-integrity-v1"
      },
      "created_at": "2026-10-31T01:45:41.162011+00:00"
    },
    {
      "id": "24f83de3-770c-48e5-840c-f4cdbacff00e",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "sequence": 8,
      "event_name": "verification_started",
      "state": "VERIFYING",
      "request_id": "80612fa4-06ff-4b7e-91c4-bad4503a4e10",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "accb1742-2c09-4424-a19f-8ee103927f2f",
        "runbook_id": "storage-integrity-v1"
      },
      "created_at": "2026-10-31T01:45:41.162011+00:00"
    },
    {
      "id": "f6c31005-67b7-4ac1-9cd7-b4df696d6439",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "sequence": 9,
      "event_name": "recovery_verification",
      "state": "INVESTIGATING",
      "request_id": "80612fa4-06ff-4b7e-91c4-bad4503a4e10",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "accb1742-2c09-4424-a19f-8ee103927f2f",
        "runbook_id": "storage-integrity-v1",
        "checks": {
          "capacity_ok": true,
          "node_reachable": true,
          "authorization_valid": true,
          "within_deadline": true,
          "restore_checksum_matched": false,
          "backup_completed": true
        },
        "verified": false,
        "failure_category": "VERIFICATION_FAILURE"
      },
      "created_at": "2026-10-31T01:45:41.164012+00:00"
    },
    {
      "id": "901a9f38-00d0-4a71-bcf2-af279d4a2756",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "sequence": 10,
      "event_name": "investigation_started",
      "state": "INVESTIGATING",
      "request_id": "164a6eea-722b-4436-a9bf-cc6d521fea84",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "6e908737-79e5-4f8b-9e7b-4d0f5366f6d5",
        "runbook_id": "storage-integrity-v1",
        "job_ids": [
          "13cadbfe-41d6-4014-afe2-4093a934d99b"
        ],
        "before": {
          "simulated": true,
          "capacity_used_percent": 45,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": false,
          "backup_error_code": "NONE"
        }
      },
      "created_at": "2026-10-31T01:45:41.167082+00:00"
    },
    {
      "id": "a30aec45-c6e0-4a91-8984-1e45f56aeead",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "sequence": 11,
      "event_name": "remediation_started",
      "state": "REMEDIATING",
      "request_id": "164a6eea-722b-4436-a9bf-cc6d521fea84",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "6e908737-79e5-4f8b-9e7b-4d0f5366f6d5",
        "runbook_id": "storage-integrity-v1"
      },
      "created_at": "2026-10-31T01:45:41.167082+00:00"
    },
    {
      "id": "55ed7ce1-9b60-45ac-8c59-f2339d0b19de",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "sequence": 12,
      "event_name": "verification_started",
      "state": "VERIFYING",
      "request_id": "164a6eea-722b-4436-a9bf-cc6d521fea84",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "6e908737-79e5-4f8b-9e7b-4d0f5366f6d5",
        "runbook_id": "storage-integrity-v1"
      },
      "created_at": "2026-10-31T01:45:41.167082+00:00"
    },
    {
      "id": "92089fa4-bbfa-4cb6-b6eb-86722a5173c1",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "sequence": 13,
      "event_name": "recovery_verification",
      "state": "ESCALATION_REQUIRED",
      "request_id": "164a6eea-722b-4436-a9bf-cc6d521fea84",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "6e908737-79e5-4f8b-9e7b-4d0f5366f6d5",
        "runbook_id": "storage-integrity-v1",
        "checks": {
          "capacity_ok": true,
          "node_reachable": true,
          "authorization_valid": true,
          "within_deadline": true,
          "restore_checksum_matched": false,
          "backup_completed": true
        },
        "verified": false,
        "failure_category": "VERIFICATION_FAILURE"
      },
      "created_at": "2026-10-31T01:45:41.168061+00:00"
    },
    {
      "id": "b2239287-d1d7-47f2-becb-def88a348f85",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "sequence": 14,
      "event_name": "escalation_required",
      "state": "ESCALATION_REQUIRED",
      "request_id": "164a6eea-722b-4436-a9bf-cc6d521fea84",
      "evidence": {
        "simulated": true,
        "remediation_attempt_id": "6e908737-79e5-4f8b-9e7b-4d0f5366f6d5",
        "runbook_id": "storage-integrity-v1",
        "reason": "Bounded retry limit exhausted"
      },
      "created_at": "2026-10-31T01:45:41.168061+00:00"
    }
  ],
  "events_truncated": false,
  "attempts": [
    {
      "id": "7a033089-14db-43ab-912a-a715836a4536",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "number": 1,
      "action": "simulate-clean-backup",
      "status": "FAILED",
      "action_applied": true,
      "recovery_verified": false,
      "failure_category": "VERIFICATION_FAILURE",
      "evidence": {
        "simulated": true,
        "policy_version": "storage-simulation-v1",
        "checks": {
          "capacity_ok": true,
          "node_reachable": true,
          "authorization_valid": true,
          "within_deadline": true,
          "restore_checksum_matched": false,
          "backup_completed": true
        },
        "job_ids": [
          "13cadbfe-41d6-4014-afe2-4093a934d99b"
        ],
        "before": {
          "simulated": true,
          "capacity_used_percent": 45,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": false,
          "backup_error_code": "INTEGRITY"
        },
        "after": {
          "simulated": true,
          "capacity_used_percent": 45,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": false,
          "backup_error_code": "NONE"
        }
      },
      "request_id": "d68108b7-57de-4a33-84ce-6f919de105be",
      "started_at": "2026-10-31T01:45:41.157515+00:00",
      "finished_at": "2026-10-31T01:45:41.157515+00:00"
    },
    {
      "id": "accb1742-2c09-4424-a19f-8ee103927f2f",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "number": 2,
      "action": "simulate-clean-backup",
      "status": "FAILED",
      "action_applied": true,
      "recovery_verified": false,
      "failure_category": "VERIFICATION_FAILURE",
      "evidence": {
        "simulated": true,
        "policy_version": "storage-simulation-v1",
        "checks": {
          "capacity_ok": true,
          "node_reachable": true,
          "authorization_valid": true,
          "within_deadline": true,
          "restore_checksum_matched": false,
          "backup_completed": true
        },
        "job_ids": [
          "13cadbfe-41d6-4014-afe2-4093a934d99b"
        ],
        "before": {
          "simulated": true,
          "capacity_used_percent": 45,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": false,
          "backup_error_code": "NONE"
        },
        "after": {
          "simulated": true,
          "capacity_used_percent": 45,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": false,
          "backup_error_code": "NONE"
        }
      },
      "request_id": "80612fa4-06ff-4b7e-91c4-bad4503a4e10",
      "started_at": "2026-10-31T01:45:41.162011+00:00",
      "finished_at": "2026-10-31T01:45:41.162011+00:00"
    },
    {
      "id": "6e908737-79e5-4f8b-9e7b-4d0f5366f6d5",
      "incident_id": "ef4266f7-2d96-4c5a-9509-3fa6a38d87b5",
      "number": 3,
      "action": "simulate-clean-backup",
      "status": "FAILED",
      "action_applied": true,
      "recovery_verified": false,
      "failure_category": "VERIFICATION_FAILURE",
      "evidence": {
        "simulated": true,
        "policy_version": "storage-simulation-v1",
        "checks": {
          "capacity_ok": true,
          "node_reachable": true,
          "authorization_valid": true,
          "within_deadline": true,
          "restore_checksum_matched": false,
          "backup_completed": true
        },
        "job_ids": [
          "13cadbfe-41d6-4014-afe2-4093a934d99b"
        ],
        "before": {
          "simulated": true,
          "capacity_used_percent": 45,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": false,
          "backup_error_code": "NONE"
        },
        "after": {
          "simulated": true,
          "capacity_used_percent": 45,
          "reachable": true,
          "credential_valid": true,
          "backup_elapsed_seconds": 12,
          "checksum_valid": false,
          "backup_error_code": "NONE"
        }
      },
      "request_id": "164a6eea-722b-4436-a9bf-cc6d521fea84",
      "started_at": "2026-10-31T01:45:41.167082+00:00",
      "finished_at": "2026-10-31T01:45:41.167082+00:00"
    }
  ],
  "runbook": {
    "id": "storage-integrity-v1",
    "failure_category": "INTEGRITY",
    "title": "Simulated restore checksum mismatch",
    "action": "simulate-clean-backup",
    "evidence": [
      "checksum_valid",
      "backup_error_code"
    ],
    "steps": [
      "Inspect checksum mismatch",
      "Simulate rebuilding the disposable backup",
      "Retry affected simulated backups"
    ],
    "verification": [
      "New backup checksum valid",
      "Backup retry completed",
      "Restore checksum matched"
    ],
    "escalation": "Escalate after three unsuccessful attempts; preserve original evidence for review.",
    "version": 1,
    "simulated": true
  },
  "recovery_verified": false,
  "observed_at": "2026-10-31T01:45:41.171570+00:00",
  "continuous_monitoring": false,
  "recovery_evidence_status": "NOT_VERIFIED"
};
