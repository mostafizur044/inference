from collections import deque
from dataclasses import dataclass, field
from threading import Lock
from time import monotonic

try:
    import psutil
except Exception:  # pragma: no cover
    psutil = None


def _initial_request_counts() -> dict[str, int]:
    return {
        "success": 0,
        "timeout": 0,
        "queue_full": 0,
        "error": 0,
    }


@dataclass(slots=True)
class MetricsStore:
    request_counts: dict[str, int] = field(default_factory=_initial_request_counts)
    requests_in_flight: int = 0
    queue_depth: int = 0
    queue_capacity: int = 0
    batches_total: int = 0
    batch_failures_total: int = 0
    started_at: float = field(default_factory=monotonic)
    latency_samples: deque[float] = field(default_factory=lambda: deque(maxlen=2048))
    _lock: Lock = field(default_factory=Lock)
    _process: object | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if psutil is not None:
            self._process = psutil.Process()
            self._process.cpu_percent(interval=None)

    def record_request_started(self) -> float:
        with self._lock:
            self.requests_in_flight += 1
        return monotonic()

    def record_request_finished(self, status: str, started_at: float) -> None:
        duration = max(0.0, monotonic() - started_at)
        with self._lock:
            self.request_counts[status] = self.request_counts.get(status, 0) + 1
            self.requests_in_flight = max(0, self.requests_in_flight - 1)
            self.latency_samples.append(duration)

    def observe_queue_depth(self, depth: int, capacity: int) -> None:
        with self._lock:
            self.queue_depth = depth
            self.queue_capacity = capacity

    def observe_queue_wait(self, seconds: float) -> None:
        return None

    def record_batch(self, size: int) -> None:
        with self._lock:
            self.batches_total += 1

    def record_batch_failure(self) -> None:
        with self._lock:
            self.batch_failures_total += 1

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            total_requests = sum(self.request_counts.values())
            uptime_seconds = max(0.0, monotonic() - self.started_at)
            requests_per_second = total_requests / uptime_seconds if uptime_seconds else 0.0
            percentiles = _calculate_percentiles(list(self.latency_samples))
            resources = _collect_resource_metrics(self._process)

            return {
                "backend": None,
                "uptime_seconds": uptime_seconds,
                "requests": {
                    "total": total_requests,
                    "success": self.request_counts.get("success", 0),
                    "errors": (
                        self.request_counts.get("timeout", 0)
                        + self.request_counts.get("queue_full", 0)
                        + self.request_counts.get("error", 0)
                    ),
                    "in_flight": self.requests_in_flight,
                    "per_second": requests_per_second,
                },
                "latency_seconds": {
                    "p50": percentiles["p50"],
                    "p80": percentiles["p80"],
                    "p90": percentiles["p90"],
                    "p95": percentiles["p95"],
                    "p99": percentiles["p99"],
                },
                "queue": {
                    "depth": self.queue_depth,
                    "capacity": self.queue_capacity,
                },
                "batches": {
                    "total": self.batches_total,
                    "failures": self.batch_failures_total,
                },
                "resources": resources,
            }

    def reset(self) -> None:
        with self._lock:
            self.request_counts = _initial_request_counts()
            self.requests_in_flight = 0
            self.queue_depth = 0
            self.queue_capacity = 0
            self.batches_total = 0
            self.batch_failures_total = 0
            self.started_at = monotonic()
            self.latency_samples.clear()
        if self._process is not None:
            self._process.cpu_percent(interval=None)


def _calculate_percentiles(samples: list[float]) -> dict[str, float]:
    if not samples:
        return {"p50": 0.0, "p80": 0.0, "p90": 0.0, "p95": 0.0, "p99": 0.0}

    ordered = sorted(samples)
    return {
        "p50": _percentile(ordered, 0.50),
        "p80": _percentile(ordered, 0.80),
        "p90": _percentile(ordered, 0.90),
        "p95": _percentile(ordered, 0.95),
        "p99": _percentile(ordered, 0.99),
    }


def _percentile(samples: list[float], quantile: float) -> float:
    if len(samples) == 1:
        return samples[0]
    index = (len(samples) - 1) * quantile
    lower = int(index)
    upper = min(lower + 1, len(samples) - 1)
    fraction = index - lower
    return samples[lower] + (samples[upper] - samples[lower]) * fraction


def _collect_resource_metrics(process: object | None) -> dict[str, float | int | None]:
    if process is None:
        return {
            "cpu_percent": None,
            "memory_rss_mb": None,
            "memory_vms_mb": None,
            "thread_count": None,
        }

    memory_info = process.memory_info()
    return {
        "cpu_percent": process.cpu_percent(interval=None),
        "memory_rss_mb": round(memory_info.rss / (1024 * 1024), 2),
        "memory_vms_mb": round(memory_info.vms / (1024 * 1024), 2),
        "thread_count": process.num_threads(),
    }


METRICS = MetricsStore()


def observe_queue_depth(depth: int, capacity: int) -> None:
    METRICS.observe_queue_depth(depth, capacity)


def record_request_started() -> float:
    return METRICS.record_request_started()


def record_request_finished(status: str, started_at: float) -> None:
    METRICS.record_request_finished(status, started_at)


def observe_queue_wait(seconds: float) -> None:
    METRICS.observe_queue_wait(seconds)


def record_batch(size: int) -> None:
    METRICS.record_batch(size)


def record_batch_failure() -> None:
    METRICS.record_batch_failure()


def get_metrics_snapshot() -> dict[str, object]:
    return METRICS.snapshot()


def reset_metrics() -> None:
    METRICS.reset()