"""Small dependency-free Prometheus-compatible request metrics collector."""

from collections import defaultdict
from threading import Lock


class RequestMetrics:
    def __init__(self):
        self._lock = Lock()
        self._requests = defaultdict(int)
        self._durations_ms = defaultdict(float)

    def record(self, method: str, route: str, status_code: int, duration_ms: float):
        key = (method, route, str(status_code))
        with self._lock:
            self._requests[key] += 1
            self._durations_ms[key] += duration_ms

    def render_prometheus(self) -> str:
        lines = [
            "# HELP nexus_http_requests_total Total HTTP requests.",
            "# TYPE nexus_http_requests_total counter",
        ]
        with self._lock:
            for (method, route, status_code), count in sorted(self._requests.items()):
                labels = (
                    f'method="{method}",route="{route}",status_code="{status_code}"'
                )
                lines.append(f"nexus_http_requests_total{{{labels}}} {count}")
            lines.extend(
                [
                    "# HELP nexus_http_request_duration_ms_sum Sum of HTTP request durations in milliseconds.",
                    "# TYPE nexus_http_request_duration_ms_sum counter",
                ]
            )
            for (method, route, status_code), duration in sorted(
                self._durations_ms.items()
            ):
                labels = (
                    f'method="{method}",route="{route}",status_code="{status_code}"'
                )
                lines.append(
                    f"nexus_http_request_duration_ms_sum{{{labels}}} {duration:.3f}"
                )
        return "\n".join(lines) + "\n"


request_metrics = RequestMetrics()
