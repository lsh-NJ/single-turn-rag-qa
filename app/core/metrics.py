"""进程内最小指标注册表。

这里的实现刻意不依赖额外 SDK：Week20 只要求能暴露可抓取的 Prometheus
文本指标，并保证单进程内线程安全。多进程部署时应换成 Prometheus
client 的多进程模式或独立 metrics sidecar。
"""

from __future__ import annotations

import math
import threading
from collections.abc import Mapping
from dataclasses import dataclass, field

LabelPairs = tuple[tuple[str, str], ...]
MetricKey = tuple[str, LabelPairs]

HTTP_DURATION_BUCKETS = (
    0.005,
    0.01,
    0.025,
    0.05,
    0.1,
    0.25,
    0.5,
    1.0,
    2.5,
    5.0,
    10.0,
)


def _format_number(value: float) -> str:
    if math.isinf(value):
        return "+Inf"
    if value.is_integer():
        return str(int(value))
    return repr(value)


def _escape_label_value(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace('"', '\\"')
    )


def _label_string(labels: LabelPairs) -> str:
    if not labels:
        return ""
    rendered = ",".join(
        f'{name}="{_escape_label_value(value)}"' for name, value in labels
    )
    return "{" + rendered + "}"


@dataclass(slots=True)
class _Histogram:
    buckets: tuple[float, ...]
    bucket_counts: list[int] = field(default_factory=list)
    count: int = 0
    total: float = 0.0

    def __post_init__(self) -> None:
        if not self.bucket_counts:
            self.bucket_counts = [0] * len(self.buckets)

    def observe(self, value: float) -> None:
        self.count += 1
        self.total += value
        for index, upper_bound in enumerate(self.buckets):
            if value <= upper_bound:
                self.bucket_counts[index] += 1


class MetricsRegistry:
    """保存 counter、gauge 和 histogram，并渲染 Prometheus 文本。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[MetricKey, float] = {}
        self._gauges: dict[MetricKey, float] = {}
        self._histograms: dict[MetricKey, _Histogram] = {}

    @staticmethod
    def _labels(labels: Mapping[str, str] | None) -> LabelPairs:
        if labels is None:
            return ()
        return tuple(sorted((str(key), str(value)) for key, value in labels.items()))

    def increment(
        self,
        name: str,
        *,
        labels: Mapping[str, str] | None = None,
        value: float = 1.0,
    ) -> None:
        key = (name, self._labels(labels))
        with self._lock:
            self._counters[key] = self._counters.get(key, 0.0) + value

    def set_gauge(
        self,
        name: str,
        value: float,
        *,
        labels: Mapping[str, str] | None = None,
    ) -> None:
        key = (name, self._labels(labels))
        with self._lock:
            self._gauges[key] = value

    def change_gauge(
        self,
        name: str,
        delta: float,
        *,
        labels: Mapping[str, str] | None = None,
    ) -> None:
        key = (name, self._labels(labels))
        with self._lock:
            self._gauges[key] = self._gauges.get(key, 0.0) + delta

    def observe(
        self,
        name: str,
        value: float,
        *,
        labels: Mapping[str, str] | None = None,
        buckets: tuple[float, ...] = HTTP_DURATION_BUCKETS,
    ) -> None:
        key = (name, self._labels(labels))
        with self._lock:
            histogram = self._histograms.get(key)
            if histogram is None:
                histogram = _Histogram(buckets=buckets)
                self._histograms[key] = histogram
            histogram.observe(value)

    def record_http_request(
        self,
        *,
        method: str,
        path: str,
        status_code: int,
        duration_seconds: float,
    ) -> None:
        labels = {
            "method": method,
            "path": path,
            "status": str(status_code),
        }
        self.increment("http_requests_total", labels=labels)
        self.observe(
            "http_request_duration_seconds",
            duration_seconds,
            labels=labels,
        )

    def render(self) -> str:
        with self._lock:
            counters = dict(self._counters)
            gauges = dict(self._gauges)
            histograms = {
                key: _Histogram(
                    buckets=histogram.buckets,
                    bucket_counts=list(histogram.bucket_counts),
                    count=histogram.count,
                    total=histogram.total,
                )
                for key, histogram in self._histograms.items()
            }

        lines: list[str] = []
        lines.extend(self._render_counters(counters))
        lines.extend(self._render_gauges(gauges))
        lines.extend(self._render_histograms(histograms))
        return "\n".join(lines) + ("\n" if lines else "")

    @staticmethod
    def _render_counters(counters: dict[MetricKey, float]) -> list[str]:
        lines: list[str] = []
        for name in sorted({name for name, _ in counters}):
            lines.append(f"# HELP {name} Total count.")
            lines.append(f"# TYPE {name} counter")
            for (metric_name, labels), value in sorted(counters.items()):
                if metric_name != name:
                    continue
                lines.append(
                    f"{name}{_label_string(labels)} {_format_number(value)}"
                )
        return lines

    @staticmethod
    def _render_gauges(gauges: dict[MetricKey, float]) -> list[str]:
        lines: list[str] = []
        for name in sorted({name for name, _ in gauges}):
            lines.append(f"# HELP {name} Current value.")
            lines.append(f"# TYPE {name} gauge")
            for (metric_name, labels), value in sorted(gauges.items()):
                if metric_name != name:
                    continue
                lines.append(
                    f"{name}{_label_string(labels)} {_format_number(value)}"
                )
        return lines

    @staticmethod
    def _render_histograms(
        histograms: dict[MetricKey, _Histogram],
    ) -> list[str]:
        lines: list[str] = []
        for name in sorted({name for name, _ in histograms}):
            lines.append(f"# HELP {name} Observed value histogram.")
            lines.append(f"# TYPE {name} histogram")
            for (metric_name, labels), histogram in sorted(histograms.items()):
                if metric_name != name:
                    continue
                for upper_bound, bucket_count in zip(
                    histogram.buckets,
                    histogram.bucket_counts,
                    strict=True,
                ):
                    bucket_labels = labels + (
                        ("le", _format_number(upper_bound)),
                    )
                    lines.append(
                        f"{name}_bucket{_label_string(bucket_labels)} "
                        f"{bucket_count}"
                    )
                infinity_labels = labels + (("le", "+Inf"),)
                lines.append(
                    f"{name}_bucket{_label_string(infinity_labels)} "
                    f"{histogram.count}"
                )
                lines.append(
                    f"{name}_sum{_label_string(labels)} "
                    f"{_format_number(histogram.total)}"
                )
                lines.append(
                    f"{name}_count{_label_string(labels)} "
                    f"{histogram.count}"
                )
        return lines
