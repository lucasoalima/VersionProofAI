"""Pure latency statistics shared by the retrieval latency bench.

This module only uses the standard library so it can be imported without a database or any
application configuration.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class LatencyStats:
    count: int
    mean_ms: float
    p50_ms: float
    p95_ms: float
    min_ms: float
    max_ms: float


def nearest_rank_percentile(sorted_values: Sequence[float], percentile: float) -> float:
    """Nearest-rank percentile over ascending values.

    The 0-based index is ``ceil(percentile / 100 * n) - 1``, clamped to ``[0, n - 1]``.
    For example, p95 of 20 sorted samples is the 19th sample (index 18); p95 of one sample is
    that sample.
    """
    if not sorted_values:
        raise ValueError("percentile requires at least one value")
    if not 0 <= percentile <= 100:
        raise ValueError("percentile must be between 0 and 100")
    rank = math.ceil(percentile / 100 * len(sorted_values))
    index = min(max(rank - 1, 0), len(sorted_values) - 1)
    return sorted_values[index]


def summarize_latencies_ms(values: Sequence[float]) -> LatencyStats:
    """Summarize latency samples in milliseconds using deterministic nearest-rank percentiles."""
    if not values:
        raise ValueError("latency summary requires at least one sample")
    samples = sorted(float(value) for value in values)
    return LatencyStats(
        count=len(samples),
        mean_ms=sum(samples) / len(samples),
        p50_ms=nearest_rank_percentile(samples, 50),
        p95_ms=nearest_rank_percentile(samples, 95),
        min_ms=samples[0],
        max_ms=samples[-1],
    )
