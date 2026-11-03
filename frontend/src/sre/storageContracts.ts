import { isUUID } from "./contracts";
import { STORAGE_FAILURES, type BackupJob, type BackupProfile, type Runbook, type StorageDetail, type StorageIncident, type StorageNode, type StorageOverview } from "./storage";

type ObjectValue = Record<string, unknown>;
const object = (v: unknown): v is ObjectValue => !!v && typeof v === "object" && !Array.isArray(v);
const text = (v: unknown): v is string => typeof v === "string";
const instant = (v: unknown): v is string => text(v) && Number.isFinite(Date.parse(v)) && /(?:Z|[+-]\d{2}:\d{2})$/.test(v);
const count = (v: unknown): v is number => typeof v === "number" && Number.isInteger(v) && v >= 0;
const texts = (v: unknown): v is string[] => Array.isArray(v) && v.every(text);
const oneOf = (v: unknown, values: readonly string[]) => text(v) && values.includes(v);
const failure = (v: unknown) => oneOf(v, STORAGE_FAILURES);
const state = (v: unknown) => oneOf(v, ["DETECTED", "INVESTIGATING", "REMEDIATING", "VERIFYING", "RECOVERY_VERIFIED", "ESCALATION_REQUIRED"]);

function node(v: unknown): v is StorageNode {
  return object(v) && isUUID(v.id) && oneOf(v.node_key, ["sim-storage-01", "sim-storage-02", "sim-storage-03"])
    && v.simulated === true && oneOf(v.health, ["HEALTHY", "DEGRADED"]) && object(v.observation) && instant(v.observed_at);
}
export function isBackupProfile(v: unknown): v is BackupProfile {
  return object(v) && v.simulated === true
    && oneOf(v.policy_id, ["sim-policy-01", "sim-policy-02", "sim-policy-03"])
    && oneOf(v.dataset_id, ["simulated-dataset-01", "simulated-dataset-02", "simulated-dataset-03"])
    && oneOf(v.backup_type, ["FULL", "INCREMENTAL"])
    && count(v.schedule_interval_seconds) && v.schedule_interval_seconds > 0
    && count(v.retention_days) && v.retention_days > 0
    && count(v.planned_bytes) && v.planned_bytes > 0 && Number.isSafeInteger(v.planned_bytes)
    && count(v.timeout_seconds) && v.timeout_seconds > 0;
}
function job(v: unknown): v is BackupJob {
  return object(v) && isUUID(v.id) && isUUID(v.node_id) && v.simulated === true
    && failure(v.failure_category) && oneOf(v.recovery_outcome, ["SUCCESS", "ACTION_FAILURE", "VERIFICATION_FAILURE"])
    && oneOf(v.status, ["PENDING", "RUNNING", "FAILED", "RETRYING", "SUCCEEDED"])
    && object(v.evidence) && (!("backup_profile" in v.evidence) || isBackupProfile(v.evidence.backup_profile))
    && instant(v.created_at) && instant(v.updated_at);
}
export function isStorageIncident(v: unknown): v is StorageIncident {
  return object(v) && isUUID(v.id) && isUUID(v.node_id) && isUUID(v.job_id) && failure(v.failure_category)
    && text(v.runbook_id) && state(v.state) && count(v.attempt_count) && v.attempt_count <= 3
    && count(v.occurrences) && v.occurrences > 0 && count(v.version) && v.version > 0
    && instant(v.detected_at) && (v.resolved_at === null || instant(v.resolved_at))
    && (v.state !== "RECOVERY_VERIFIED" || instant(v.resolved_at));
}
function runbook(v: unknown): v is Runbook {
  return object(v) && text(v.id) && text(v.title) && text(v.action) && failure(v.failure_category)
    && texts(v.evidence) && texts(v.steps) && texts(v.verification) && text(v.escalation)
    && count(v.version) && v.simulated === true;
}
export function isStorageOverview(v: unknown): v is StorageOverview {
  return object(v) && v.simulated === true && v.continuous_monitoring === false
    && typeof v.local_controls_enabled === "boolean" && text(v.policy_version) && instant(v.observed_at)
    && Array.isArray(v.nodes) && v.nodes.every(node) && v.nodes.length <= 3
    && Array.isArray(v.jobs) && v.jobs.every(job) && v.jobs.length <= 50
    && Array.isArray(v.incidents) && v.incidents.every(isStorageIncident) && v.incidents.length <= 50
    && Array.isArray(v.active_incident_records) && v.active_incident_records.every(isStorageIncident)
    && v.active_incident_records.length <= 3 && v.active_incident_records.every(item => item.state !== "RECOVERY_VERIFIED")
    && Array.isArray(v.failed_job_records) && v.failed_job_records.every(job)
    && v.failed_job_records.length <= 30 && v.failed_job_records.every(item => item.status === "FAILED")
    && Array.isArray(v.runbooks) && v.runbooks.every(runbook) && v.runbooks.length === 5
    && count(v.total_jobs) && count(v.total_incidents) && count(v.active_incidents) && count(v.failed_jobs) && count(v.limit);
}
export function isStorageDetail(v: unknown): v is StorageDetail {
  if (!object(v) || v.simulated !== true || v.continuous_monitoring !== false || !instant(v.observed_at)
    || !isStorageIncident(v.incident) || !node(v.node) || !job(v.detection_job) || !runbook(v.runbook)
    || v.incident.node_id !== v.node.id || v.incident.job_id !== v.detection_job.id
    || v.detection_job.node_id !== v.node.id || v.incident.runbook_id !== v.runbook.id
    || v.detection_job.failure_category !== v.incident.failure_category
    || v.runbook.failure_category !== v.incident.failure_category
    || typeof v.recovery_verified !== "boolean" || typeof v.events_truncated !== "boolean") return false;
  if (!oneOf(v.recovery_evidence_status, ["VERIFIED", "INCONSISTENT", "NOT_VERIFIED"])
    || (v.recovery_evidence_status === "VERIFIED") !== v.recovery_verified) return false;
  const id = v.incident.id;
  const book = v.runbook;
  if (!Array.isArray(v.events) || v.events.length > 40 || !v.events.every(event =>
    object(event) && isUUID(event.id) && event.incident_id === id && count(event.sequence) && event.sequence > 0
    && text(event.event_name) && state(event.state) && instant(event.created_at)
    && isUUID(event.request_id) && object(event.evidence))) return false;
  if (!Array.isArray(v.attempts) || v.attempts.length > 3 || !v.attempts.every(attempt =>
    object(attempt) && isUUID(attempt.id) && attempt.incident_id === id && count(attempt.number)
    && text(attempt.action) && oneOf(attempt.status, ["SUCCEEDED", "FAILED"])
    && attempt.action === book.action && typeof attempt.action_applied === "boolean" && typeof attempt.recovery_verified === "boolean"
    && (attempt.failure_category === null || text(attempt.failure_category))
    && object(attempt.evidence) && object(attempt.evidence.checks)
    && Object.values(attempt.evidence.checks).every(value => typeof value === "boolean")
    && texts(attempt.evidence.job_ids) && instant(attempt.started_at) && instant(attempt.finished_at))) return false;
  const events = v.events;
  if (!events.length || v.events.at(-1).sequence !== v.incident.version
    || (!v.events_truncated && v.events[0].sequence !== 1)
    || v.events.some((event, index) => index > 0 && event.sequence !== events[index - 1].sequence + 1)
    || v.attempts.length !== v.incident.attempt_count
    || v.attempts.some((attempt, index) => attempt.number !== index + 1)) return false;
  if (v.recovery_verified) {
    const last = v.attempts.at(-1);
    if (v.incident.state !== "RECOVERY_VERIFIED" || !last || last.status !== "SUCCEEDED"
      || last.recovery_verified !== true || last.action_applied !== true
      || !["capacity_ok", "node_reachable", "authorization_valid", "within_deadline",
           "restore_checksum_matched", "backup_completed"].every(key => last.evidence.checks[key] === true)
      || Object.keys(last.evidence.checks).length !== 6) return false;
  }
  return true;
}

