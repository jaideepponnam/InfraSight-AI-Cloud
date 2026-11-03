"""Bounded local interview preflight and explicit simulated exercise. No hosted targets."""

import json
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic, sleep
from uuid import UUID, uuid4

import httpx
from sqlalchemy.engine import make_url

from infrasight.storage.runbooks import NODE_KEYS

ORIGINS = {
    "api": "http://127.0.0.1:8000",
    "prometheus": "http://127.0.0.1:9090",
    "grafana": "http://127.0.0.1:3000",
    "elasticsearch": "http://127.0.0.1:9200",
    "kibana": "http://127.0.0.1:5601",
}


class CheckFailure(Exception):
    """Messages are fixed diagnostics, never response bodies or credentials."""


def require(condition, message):
    if not condition:
        raise CheckFailure(message)


class LocalVerifier:
    def __init__(self, settings, client, grafana_password=None):
        database = make_url(settings.database_url.get_secret_value())
        require(
            settings.app_env in {"development", "test"}
            and database.host in {"127.0.0.1", "localhost", "::1"}
            and database.database == "infrasight_storage_demo"
            and not (set(database.query) - {"sslmode"}),
            "Verification requires the isolated loopback demo database.",
        )
        self.settings, self.client = settings, client
        self.grafana_password = grafana_password
        self.results = []
        self.incidents = []
        self.scope_verified = False
        self.backend_ready = False
        self.started = monotonic()

    def request(self, origin, path, expected=200, method="GET", **options):
        require(monotonic() - self.started < 45, "Verification deadline exceeded.")
        require(
            path.startswith("/") and not path.startswith("//"), "Invalid local verification path."
        )
        response = self.client.request(
            method,
            ORIGINS[origin] + path,
            follow_redirects=False,
            timeout=max(0.1, min(5, 45 - (monotonic() - self.started))),
            **options,
        )
        require(
            response.status_code == expected,
            f"Expected HTTP {expected}; received {response.status_code}.",
        )
        require(len(response.content) <= 1_000_000, "Response exceeded verification size bound.")
        return response

    def api(self, path, *, body=None, admin=False):
        headers = {"X-API-Key": self.settings.api_read_key.get_secret_value()}
        if admin:
            headers["X-Admin-Key"] = self.settings.api_admin_key.get_secret_value()
        result = self.request(
            "api",
            "/api/v1/storage/" + path,
            method="POST" if body is not None else "GET",
            headers=headers,
            **({"json": body} if body is not None else {}),
        ).json()
        return result["data"]

    def check(self, name, operation):
        try:
            detail = operation()
        except CheckFailure as exc:
            self.results.append({"name": name, "status": "FAILED", "detail": str(exc)})
        except httpx.TransportError as exc:
            self.results.append(
                {
                    "name": name,
                    "status": "UNAVAILABLE",
                    "detail": type(exc).__name__,
                }
            )
        except Exception as exc:
            self.results.append(
                {
                    "name": name,
                    "status": "FAILED",
                    "detail": type(exc).__name__,
                }
            )
        else:
            self.results.append({"name": name, "status": "PASSED", "detail": detail or "Verified."})

    def backend(self):
        headers = {"X-API-Key": self.settings.api_read_key.get_secret_value()}
        identity = self.request(
            "api",
            "/api/v1/storage/demo/context",
            headers=headers,
        ).json()["data"]
        require(
            identity.get("local_verification_allowed") is True
            and identity.get("simulated") is True
            and identity.get("application") == "infrasight-storage-demo-v1",
            "Listener is not the isolated local storage demo.",
        )
        self.scope_verified = True
        self.request("api", "/health")
        self.request("api", "/health/ready")
        self.request("api", "/api/v1/storage/overview", expected=401)
        overview = self.api("overview?limit=3")
        require(overview["simulated"] is True, "Storage response is not marked simulated.")
        self.backend_ready = True
        return "Health, readiness, read authentication and simulation reads verified."

    def metrics(self):
        if not self.settings.metrics_enabled:
            self.request("api", "/metrics", expected=404)
            return "Metrics disabled as configured."
        self.request("api", "/metrics", expected=401)
        token = self.settings.metrics_token
        require(token is not None, "Missing separate local metrics credential.")
        response = self.request(
            "api",
            "/metrics",
            headers={
                "Authorization": "Bearer " + token.get_secret_value(),
            },
        )
        require(
            "# TYPE infrasight_http_requests_total counter" in response.text
            and "# TYPE infrasight_http_request_duration_seconds histogram" in response.text
            and "# TYPE infrasight_backend_available gauge" in response.text,
            "Expected application metric families are missing.",
        )
        require(
            "process_" not in response.text and "python_info" not in response.text,
            "Unexpected process information in metrics.",
        )
        return "Protected counter/gauge/histogram exposition verified."

    def exercise(self, negative=False):
        require(
            self.scope_verified and self.backend_ready,
            "Local API preflight must pass before exercises.",
        )
        require(self.settings.api_admin_key is not None, "Missing local administrative credential.")
        overview = self.api("overview?limit=3")
        occupied = {row["node_id"] for row in overview["active_incident_records"]}
        eligible = (
            [
                row["node_key"]
                for row in overview["nodes"]
                if row["id"] not in occupied and row["health"] == "HEALTHY"
            ]
            if overview["nodes"]
            else list(NODE_KEYS)
        )
        require(
            bool(eligible), "All simulated nodes have active incidents; evidence was preserved."
        )
        category = "INTEGRITY" if negative else "CAPACITY"
        request = {
            "node_key": eligible[0],
            "failure_category": category,
            "recovery_outcome": "VERIFICATION_FAILURE" if negative else "SUCCESS",
            "idempotency_key": str(uuid4()),
        }
        result = self.api("scenarios", body=request, admin=True)
        identifier = str(UUID(result["incident"]["id"]))
        replay = self.api("scenarios", body=request, admin=True)
        require(
            result["job"]["id"] == replay["job"]["id"] and replay["replayed"] is True,
            "Scenario replay was not deduplicated.",
        )
        require(
            self.api("overview?limit=3")["total_jobs"] == overview["total_jobs"] + 1,
            "Scenario replay changed the expected job count.",
        )
        attempts = 3 if negative else 1
        for _ in range(attempts):
            key = str(uuid4())
            result = self.api(
                f"incidents/{identifier}/remediate",
                body={"idempotency_key": key},
                admin=True,
            )
            repeated = self.api(
                f"incidents/{identifier}/remediate",
                body={"idempotency_key": key},
                admin=True,
            )
            require(
                result["attempt"]["id"] == repeated["attempt"]["id"] and repeated["replayed"],
                "Remediation replay created a different attempt.",
            )
        detail = self.api(f"incidents/{identifier}")
        require(len(detail["attempts"]) == attempts, "Unexpected remediation attempt count.")
        if negative:
            require(
                detail["incident"]["state"] == "ESCALATION_REQUIRED"
                and detail["recovery_verified"] is False
                and detail["detection_job"]["status"] == "FAILED"
                and all(
                    a["action_applied"]
                    and not a["recovery_verified"]
                    and a["evidence"]["checks"]["restore_checksum_matched"] is False
                    for a in detail["attempts"]
                ),
                "Failed verification did not preserve failure and escalate.",
            )
            headers = {
                "X-API-Key": self.settings.api_read_key.get_secret_value(),
                "X-Admin-Key": self.settings.api_admin_key.get_secret_value(),
            }
            self.request(
                "api",
                f"/api/v1/storage/incidents/{identifier}/remediate",
                method="POST",
                expected=429,
                headers=headers,
                json={"idempotency_key": str(uuid4())},
            )
        else:
            require(
                detail["recovery_verified"] is True
                and detail["recovery_evidence_status"] == "VERIFIED"
                and all(detail["attempts"][-1]["evidence"]["checks"].values()),
                "Recovery audit evidence was not corroborated.",
            )
        self.incidents.append(identifier)
        outcome = "escalation" if negative else "verified recovery"
        return f"Incident {identifier}: {outcome} and replay checks passed."

    def correlated_logs(self):
        require(bool(self.incidents), "No completed exercise is available for log correlation.")
        require(bool(self.settings.log_file), "Local file logging is not enabled.")
        required = {
            "backup_failure_detected",
            "incident_created",
            "runbook_selected",
            "remediation_started",
            "remediation_completed",
            "recovery_verification",
        }
        seen = {identifier: set() for identifier in self.incidents}
        log = Path(self.settings.log_file)
        for path in log.parent.glob(log.name + "*"):
            with path.open(encoding="utf-8-sig") as source:
                for line in source:
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(record, dict) and record.get("incident_id") in seen:
                        seen[record["incident_id"]].add(record.get("event"))
        require(
            all(required <= events for events in seen.values()),
            "Expected correlated exercise events are missing from local JSONL.",
        )
        return "Incident, runbook, remediation and recovery log correlation verified."

    def prometheus(self):
        for query in (
            'up{job="infrasight-api"}',
            'sum(infrasight_http_requests_total{job="infrasight-api"})',
        ):
            result = self.request(
                "prometheus",
                "/api/v1/query",
                params={"query": query},
            ).json()
            require(result["status"] == "success", "Prometheus query did not succeed.")
            rows = result["data"]["result"]
            require(
                rows and float(rows[0]["value"][1]) > 0,
                "No successful API scrape/application measurements; allow two scrapes.",
            )
        return "Live API scrape and actual application request measurements verified."

    def grafana(self):
        require(bool(self.grafana_password), "Missing ignored local Grafana password file.")
        result = self.request(
            "grafana",
            "/api/dashboards/uid/infrasight-sre-local",
            auth=("local-demo", self.grafana_password),
        ).json()["dashboard"]
        require(
            result["uid"] == "infrasight-sre-local"
            and len(result["panels"]) >= 11
            and any(
                "histogram_quantile(0.95" in target.get("expr", "")
                for panel in result["panels"]
                for target in panel.get("targets", [])
            ),
            "Expected provisioned dashboard or p95 panel is missing.",
        )
        return "Authenticated Grafana provisioning and p95 query verified."

    def elk(self):
        cluster = self.request("elasticsearch", "/_cluster/health").json()
        require(cluster["status"] in {"green", "yellow"}, "Elasticsearch cluster is not ready.")
        self.request("kibana", "/api/status")
        parameters = {"ignore_unavailable": "true", "allow_no_indices": "true"}
        if self.incidents:
            parameters["q"] = 'incident_id:"' + self.incidents[-1] + '"'
        ingestion_deadline = min(self.started + 45, monotonic() + 12)
        while True:
            documents = self.request(
                "elasticsearch",
                "/infrasight-local-*/_count",
                params=parameters,
            ).json()
            if documents["count"] > 0:
                break
            require(
                monotonic() < ingestion_deadline,
                "No matching ingested application logs within the verification deadline.",
            )
            sleep(min(1, max(0, ingestion_deadline - monotonic())))
        return "Elasticsearch, Kibana status and ingested application log documents verified."

    def run(self, *, exercise=False, negative=False, observability=False, elk=False):
        require(not negative or exercise, "Negative exercise requires explicit exercise mode.")
        self.check("backend", self.backend)
        if not self.scope_verified:
            self.results.append(
                {
                    "name": "local_scope_gate",
                    "status": "BLOCKED",
                    "detail": (
                        "Identity check failed; no readiness, metrics, "
                        "exercise or stack checks were attempted."
                    ),
                }
            )
            return {
                "timestamp": datetime.now(UTC).isoformat(),
                "simulated": True,
                "ok": False,
                "checks": self.results,
                "exercise_incident_ids": [],
                "not_requested": ["checks blocked by local identity gate"],
            }
        self.check("metrics", self.metrics)
        if exercise:
            self.check("successful_storage_exercise", self.exercise)
            if negative:
                self.check(
                    "failed_verification_and_escalation", lambda: self.exercise(negative=True)
                )
            self.check("structured_log_correlation", self.correlated_logs)
        if observability:
            self.check("prometheus_scrape_and_measurements", self.prometheus)
            self.check("grafana_provisioning", self.grafana)
        if elk:
            self.check("elastic_ingestion_and_kibana", self.elk)
        return {
            "timestamp": datetime.now(UTC).isoformat(),
            "simulated": True,
            "ok": all(row["status"] == "PASSED" for row in self.results),
            "checks": self.results,
            "exercise_incident_ids": self.incidents,
            "not_requested": [
                name
                for name, requested in (
                    ("exercise", exercise),
                    ("observability", observability),
                    ("elk", elk),
                )
                if not requested
            ],
        }
