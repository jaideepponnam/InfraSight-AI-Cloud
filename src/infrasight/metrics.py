"""Small bounded Prometheus text exporter; no process, host or dependency information.

No optional monitoring service is imported or contacted. All label values are selected
from server-owned enums or route templates. Updates are thread safe, per application.
"""

from collections import defaultdict
from threading import Lock

BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 120)


def label_text(labels):
    if not labels:
        return ""

    def escape(value):
        return str(value).replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')

    return "{" + ",".join(f'{key}="{escape(value)}"' for key, value in labels.items()) + "}"


class Metrics:
    def __init__(self):
        self.lock = Lock()
        self.requests = defaultdict(int)
        self.latencies = defaultdict(lambda: [0, 0.0, [0] * len(BUCKETS)])
        self.failures = defaultdict(int)
        self.incidents = 0
        self.remediations = {"SUCCEEDED": 0, "FAILED": 0}
        self.recoveries = {"VERIFIED": 0, "FAILED": 0}
        self.remediation_latency = [0, 0.0, [0] * len(BUCKETS)]

    @staticmethod
    def observe(histogram, duration):
        histogram[0] += 1
        histogram[1] += duration
        for index, bound in enumerate(BUCKETS):
            histogram[2][index] += int(duration <= bound)

    def http(self, method, route, status, seconds):
        method = method if method in {"GET", "POST", "OPTIONS", "HEAD"} else "OTHER"
        status_class = f"{status // 100}xx"
        with self.lock:
            # Initialize known status classes only after observing a real route.
            # This lets a healthy error-rate panel show zero rather than absent series.
            for known_status in ("1xx", "2xx", "3xx", "4xx", "5xx"):
                self.requests[(method, route, known_status)] += 0
            self.requests[(method, route, status_class)] += 1
            self.observe(self.latencies[(method, route)], seconds)

    def backup_failure(self, category, created):
        from infrasight.storage.runbooks import FAILURES

        if category not in FAILURES:
            raise ValueError("Unknown metric category")
        with self.lock:
            self.failures[category] += 1
            self.incidents += int(created)

    def remediation(self, outcome, verified, duration):
        if outcome not in self.remediations:
            raise ValueError("Unknown metric outcome")
        with self.lock:
            self.remediations[outcome] += 1
            self.recoveries["VERIFIED" if verified else "FAILED"] += 1
            self.observe(self.remediation_latency, duration)

    def render(self, active_counts=None, database_available=None):
        from infrasight.storage.runbooks import FAILURES, STATES

        lines = []

        def family(name, kind, help_text):
            lines.extend([f"# HELP {name} {help_text}", f"# TYPE {name} {kind}"])

        def sample(name, value, **labels):
            lines.append(f"{name}{label_text(labels)} {value}")

        def histogram(name, values, **labels):
            count, total, buckets = values
            for bound, value in zip(BUCKETS, buckets, strict=True):
                sample(name + "_bucket", value, **labels, le=str(bound))
            sample(name + "_bucket", count, **labels, le="+Inf")
            sample(name + "_count", count, **labels)
            sample(name + "_sum", total, **labels)

        with self.lock:
            family(
                "infrasight_http_requests_total", "counter", "Completed application HTTP requests."
            )
            for (method, route, status), count in sorted(self.requests.items()):
                sample(
                    "infrasight_http_requests_total",
                    count,
                    method=method,
                    route=route,
                    status_class=status,
                )
            family(
                "infrasight_http_request_duration_seconds",
                "histogram",
                "Application HTTP request latency.",
            )
            for (method, route), values in sorted(self.latencies.items()):
                histogram(
                    "infrasight_http_request_duration_seconds", values, method=method, route=route
                )
            family(
                "infrasight_backend_available", "gauge", "Application listener is serving metrics."
            )
            sample("infrasight_backend_available", 1)
            if database_available is not None:
                family(
                    "infrasight_storage_evidence_available",
                    "gauge",
                    "Simulation database evidence readable at scrape time.",
                )
                sample("infrasight_storage_evidence_available", int(database_available))
            family(
                "infrasight_simulated_backup_failures_total",
                "counter",
                "Observed failures of simulated backup jobs; not production infrastructure.",
            )
            for category in FAILURES:
                sample(
                    "infrasight_simulated_backup_failures_total",
                    self.failures[category],
                    failure_category=category,
                )
            family(
                "infrasight_simulated_incidents_total",
                "counter",
                "New simulated storage incidents; correlated failures are excluded.",
            )
            sample("infrasight_simulated_incidents_total", self.incidents)
            if active_counts is not None:
                family(
                    "infrasight_simulated_active_incidents",
                    "gauge",
                    "Persisted active simulated storage incidents.",
                )
                for state in STATES:
                    if state != "RECOVERY_VERIFIED":
                        sample(
                            "infrasight_simulated_active_incidents",
                            active_counts.get(state, 0),
                            state=state,
                        )
            family(
                "infrasight_simulated_remediations_total",
                "counter",
                "Completed deterministic simulated remediation attempts.",
            )
            for outcome, count in self.remediations.items():
                sample("infrasight_simulated_remediations_total", count, outcome=outcome)
            family(
                "infrasight_simulated_recoveries_total",
                "counter",
                "Independent simulated backup recovery verification outcomes.",
            )
            for outcome, count in self.recoveries.items():
                sample("infrasight_simulated_recoveries_total", count, outcome=outcome)
            family(
                "infrasight_simulated_remediation_duration_seconds",
                "histogram",
                "Duration of completed simulated remediation transactions.",
            )
            histogram("infrasight_simulated_remediation_duration_seconds", self.remediation_latency)
        return "\n".join(lines) + "\n"
