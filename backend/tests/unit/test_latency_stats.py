import math

import pytest

from app.evaluation.latency_stats import nearest_rank_percentile, summarize_latencies_ms


def test_summarize_mean_and_p95_known_samples():
    stats = summarize_latencies_ms([float(v) for v in range(1, 21)])
    assert stats.count == 20
    assert math.isclose(stats.mean_ms, 10.5)
    assert stats.p50_ms == 10.0
    # nearest rank: ceil(0.95 * 20) = 19 -> 19th sorted sample
    assert stats.p95_ms == 19.0
    assert stats.min_ms == 1.0
    assert stats.max_ms == 20.0


def test_summarize_single_sample():
    stats = summarize_latencies_ms([12.5])
    assert stats.count == 1
    assert stats.mean_ms == 12.5
    assert stats.p50_ms == 12.5
    assert stats.p95_ms == 12.5
    assert stats.min_ms == 12.5
    assert stats.max_ms == 12.5


def test_summarize_is_deterministic_and_order_independent():
    stats = summarize_latencies_ms([30.0, 10.0, 20.0])
    assert math.isclose(stats.mean_ms, 20.0)
    assert stats.p95_ms == 30.0
    assert nearest_rank_percentile([10.0, 20.0, 30.0], 95) == 30.0


def test_empty_samples_rejected():
    with pytest.raises(ValueError):
        summarize_latencies_ms([])
