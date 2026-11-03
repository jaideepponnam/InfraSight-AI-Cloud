export const STORAGE_FAILURES = ["CAPACITY", "NODE_UNREACHABLE", "CREDENTIALS_EXPIRED", "JOB_TIMEOUT", "INTEGRITY"] as const;
export type StorageFailure = typeof STORAGE_FAILURES[number];
export type RecoveryOutcome = "SUCCESS" | "ACTION_FAILURE" | "VERIFICATION_FAILURE";
export type StorageState = "DETECTED" | "INVESTIGATING" | "REMEDIATING" | "VERIFYING" | "RECOVERY_VERIFIED" | "ESCALATION_REQUIRED";
export interface StorageNode {
  id: string; node_key: string; simulated: true; health: "HEALTHY" | "DEGRADED";
  observation: Record<string, unknown>; observed_at: string;
}
export interface BackupProfile {
  simulated: true; policy_id: string; dataset_id: string; backup_type: "FULL" | "INCREMENTAL";
  schedule_interval_seconds: number; retention_days: number; planned_bytes: number; timeout_seconds: number;
}
export interface BackupJob {
  id: string; node_id: string; simulated: true; failure_category: StorageFailure;
  recovery_outcome: RecoveryOutcome; status: string; evidence: Record<string, unknown>;
  created_at: string; updated_at: string;
}
export interface StorageIncident {
  id: string; node_id: string; job_id: string; failure_category: StorageFailure;
  runbook_id: string; state: StorageState; attempt_count: number;
  occurrences: number; detected_at: string; resolved_at: string | null; version: number;
}
export interface Runbook {
  id: string; title: string; action: string; failure_category: StorageFailure;
  evidence: string[]; steps: string[]; verification: string[];
  escalation: string; version: number; simulated: true;
}
export interface StorageOverview {
  simulated: true; policy_version: string; nodes: StorageNode[]; jobs: BackupJob[];
  active_incident_records: StorageIncident[]; failed_job_records: BackupJob[];
  incidents: StorageIncident[]; runbooks: Runbook[]; total_jobs: number; total_incidents: number;
  active_incidents: number; failed_jobs: number; limit: number; observed_at: string;
  local_controls_enabled: boolean; continuous_monitoring: false;
}
export interface StorageAttempt {
  id: string; incident_id: string; number: number; action: string; status: "SUCCEEDED" | "FAILED";
  action_applied: boolean; recovery_verified: boolean; failure_category: string | null;
  evidence: { checks: Record<string, boolean>; job_ids: string[]; simulated: boolean;
    policy_version: string; before: Record<string, unknown>; after: Record<string, unknown> };
  request_id: string;
  started_at: string; finished_at: string;
}
export interface StorageDetail {
  simulated: true; policy_version: string; incident: StorageIncident; node: StorageNode; detection_job: BackupJob;
  runbook: Runbook; attempts: StorageAttempt[]; recovery_verified: boolean;
  recovery_evidence_status: "VERIFIED" | "INCONSISTENT" | "NOT_VERIFIED";
  events: { id: string; incident_id: string; sequence: number; event_name: string; state: StorageState;
    request_id: string; evidence: Record<string, unknown>; created_at: string }[];
  events_truncated: boolean; observed_at: string; continuous_monitoring: false;
}

