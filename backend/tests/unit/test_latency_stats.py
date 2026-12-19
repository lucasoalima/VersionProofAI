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


def test_nearest_rank_percentile_zero_and_hundred():
    values = [10.0, 20.0, 30.0, 40.0]
    assert nearest_rank_percentile(values, 0) == 10.0
    assert nearest_rank_percentile(values, 100) == 40.0


def test_nearest_rank_percentile_single_value():
    assert nearest_rank_percentile([7.5], 0) == 7.5
    assert nearest_rank_percentile([7.5], 50) == 7.5
    assert nearest_rank_percentile([7.5], 100) == 7.5


def test_summarize_repeated_values():
    stats = summarize_latencies_ms([5.0, 5.0, 5.0, 5.0])
    assert stats.count == 4
    assert math.isclose(stats.mean_ms, 5.0)
    assert stats.p50_ms == 5.0
    assert stats.p95_ms == 5.0
    assert stats.min_ms == 5.0
    assert stats.max_ms == 5.0


def test_summarize_out_of_order_values():
    ordered = summarize_latencies_ms([10.0, 20.0, 30.0, 40.0])
    shuffled = summarize_latencies_ms([40.0, 10.0, 30.0, 20.0])
    assert shuffled == ordered
    assert shuffled.min_ms == 10.0
    assert shuffled.max_ms == 40.0
    assert shuffled.p50_ms == 20.0
    assert shuffled.p95_ms == 40.0


def test_nearest_rank_percentile_empty_values_rejected():
    with pytest.raises(ValueError):
        nearest_rank_percentile([], 50)


@pytest.mark.parametrize("percentile", [-0.1, -1, 100.1, 101])
def test_nearest_rank_percentile_out_of_range_rejected(percentile):
    with pytest.raises(ValueError):
        nearest_rank_percentile([10.0, 20.0, 30.0], percentile)
