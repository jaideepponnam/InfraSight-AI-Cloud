"""Scout storage adapters expose persisted, simulated facts and no mutation capability."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from infrasight.ai.provider import AIError
from infrasight.sre.lifecycle import SREError


class ListArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    limit: int = Field(default=10, ge=1, le=20)


class IncidentArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    incident_id: UUID


class RunbookArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    runbook_id: Literal[
        "storage-capacity-v1",
        "storage-connectivity-v1",
        "storage-credentials-v1",
        "storage-timeout-v1",
        "storage-integrity-v1",
    ]


STORAGE_TOOLS = {
    "get_failed_backup_jobs": (
        ListArgs,
        "Read bounded FAILED simulated backup jobs; no real backups.",
    ),
    "get_storage_node_health": (
        ListArgs,
        "Read last simulated storage observations, not current infrastructure health.",
    ),
    "get_storage_incident_evidence": (
        IncidentArgs,
        "Read persisted simulated incident, timeline, runbook and recovery checks.",
    ),
    "get_storage_runbook": (
        RunbookArgs,
        "Read an allowlisted simulated runbook. Cannot execute it.",
    ),
    "get_storage_remediation_history": (
        IncidentArgs,
        "Read at most three persisted simulated remediation attempts.",
    ),
}


class StorageToolset:
    def __init__(self, queries, settings):
        self.queries, self.settings = queries, settings

    def schemas(self):
        if not self.settings.storage_simulation_enabled:
            return []
        result = []
        for name, (model, description) in STORAGE_TOOLS.items():
            schema = model.model_json_schema()
            schema.pop("title", None)
            for field in schema["properties"].values():
                field.pop("title", None)
            if "limit" in schema["properties"]:
                schema["properties"]["limit"].update(
                    maximum=min(20, self.settings.ai_max_result_rows),
                    default=min(10, self.settings.ai_max_result_rows),
                )
            result.append(
                {
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": description,
                        "parameters": schema,
                    },
                }
            )
        return result

    def execute(self, name, arguments):
        if not self.settings.storage_simulation_enabled or self.queries is None:
            raise AIError("STORAGE_SIMULATION_DISABLED", 503)
        if name not in STORAGE_TOOLS:
            raise AIError("AI_UNKNOWN_TOOL")
        try:
            args = STORAGE_TOOLS[name][0].model_validate_json(arguments)
            if isinstance(args, ListArgs):
                if "limit" not in args.model_fields_set:
                    args.limit = min(10, self.settings.ai_max_result_rows)
                if args.limit > self.settings.ai_max_result_rows:
                    raise ValueError("Bound exceeded")
        except (ValidationError, ValueError) as exc:
            raise AIError("AI_INVALID_TOOL_ARGUMENTS") from exc
        warnings = ["SIMULATED_STORAGE_ONLY", "HISTORICAL_OBSERVATIONS_NOT_CURRENT_HEALTH"]
        try:
            if name == "get_failed_backup_jobs":
                rows = self.queries.failed_jobs(args.limit)
            elif name == "get_storage_node_health":
                rows = self.queries.summary(args.limit)["nodes"][: args.limit]
            elif name == "get_storage_runbook":
                rows = [self.queries.runbook(args.runbook_id)]
            else:
                detail = self.queries.incident(
                    args.incident_id, limit=min(20, self.settings.ai_max_result_rows)
                )
                if name == "get_storage_remediation_history":
                    rows = detail["attempts"][-self.settings.ai_max_result_rows :]
                    if len(rows) < len(detail["attempts"]):
                        warnings.append("BOUNDED_REMEDIATION_HISTORY")
                else:
                    rows = [detail]
                if detail["events_truncated"]:
                    warnings.append("BOUNDED_TIMELINE")
        except SREError as exc:
            if exc.status != 404:
                raise AIError("AI_STORAGE_UNAVAILABLE", 503) from exc
            rows = []
            warnings.append("STORAGE_RECORD_NOT_FOUND")
        except Exception as exc:
            raise AIError("AI_STORAGE_UNAVAILABLE", 503) from exc
        return {
            "reference_time": datetime.now(UTC).isoformat(),
            "window_start": None,
            "window_end": None,
            "currency": None,
            "parameters": {**args.model_dump(mode="json"), "freshness_seconds": None},
            "rows": rows,
            "warnings": warnings,
            "domain": "storage_simulation",
            "simulated": True,
            "result_may_be_truncated": isinstance(args, ListArgs) and len(rows) >= args.limit,
        }


def storage_answer(evidence):
    lines = [
        "SIMULATED storage protection exercise. These are persisted local demonstration "
        "records, not customer infrastructure or current production health. "
        "Scout can recommend runbooks; only the deterministic engine can execute them."
    ]
    for item in evidence:
        lines.append(
            f"Read-only evidence: {item.tool}, retrieved {item.reference_time.isoformat()}."
        )
        if item.result.get("result_may_be_truncated") or any(
            warning.startswith("BOUNDED_") for warning in item.warnings
        ):
            lines.append(
                "Returned evidence is bounded and may omit older records; it is not a fleet total."
            )
        for row in item.result["rows"]:
            if "incident" in row:
                incident = row["incident"]
                lines.append(
                    f"Incident {incident['id']}: {incident['failure_category']}, "
                    f"{incident['state']}; detected {incident['detected_at']}. "
                    f"Runbook {incident['runbook_id']}; {incident['attempt_count']} attempts. "
                    f"Recorded simulated recovery verified: {row['recovery_verified']}."
                )
                for event in row["events"]:
                    lines.append(
                        f"Event {event['id']}: {event['event_name']}, {event['created_at']}."
                    )
            elif "recovery_verified" in row:
                lines.append(
                    f"Attempt {row['id']}: {row['status']}; recovery verified "
                    f"{row['recovery_verified']}; finished {row['finished_at']}."
                )
            elif "node_key" in row:
                lines.append(
                    f"Node {row['node_key']}: last simulated observation {row['health']} "
                    f"at {row['observed_at']}."
                )
            elif "failure_category" in row and "status" in row:
                lines.append(
                    f"Backup job {row['id']}: {row['status']}, {row['failure_category']}; "
                    f"observed {row['updated_at']}."
                )
            elif "steps" in row:
                lines.append(f"Runbook {row['id']}: {row['title']}; action {row['action']}.")
        if not item.result["rows"]:
            lines.append("No matching records returned; health and recovery cannot be established.")
    return "\n\n".join(lines)
