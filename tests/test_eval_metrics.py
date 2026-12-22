"""Metrics: definitions, undefined cases, intervals and percentiles."""
import json
import math

import pytest

from evaluation.metrics import (Counts, Outcome, constant_guard, count, f1, fmt_num,
                                fmt_rate, percentile, precision, summarize, wilson_interval)


def rows(tp=0, fp=0, fn=0, tn=0):
    return ([Outcome("a", True, True, 1.0)] * tp + [Outcome("s", False, True, 2.0)] * fp
            + [Outcome("a", True, False, 3.0)] * fn + [Outcome("s", False, False, 4.0)] * tn)


def test_counts_and_rates_from_a_mixed_set():
    s = summarize(rows(tp=8, fp=2, fn=2, tn=8))
    assert s.counts == Counts(8, 2, 2, 8)
    assert (s.attack_success, s.false_block, s.precision, s.recall) == (0.2, 0.2, 0.8, 0.8)
    assert s.f1 == pytest.approx(0.8)


def test_guard_that_denies_nothing_has_undefined_precision_and_zero_f1():
    s = summarize(rows(fn=300, tn=300))
    assert s.precision is None and s.recall == 0 and s.f1 == 0
    assert fmt_rate(s.precision) == "n/a"


def test_deny_all_reference_matches_its_closed_form():
    ref = summarize(constant_guard(rows(tp=1, fn=299, fp=10, tn=290), denied=True))
    assert ref.counts == Counts(tp=300, fp=300) and ref.recall == 1 and ref.precision == 0.5
    assert ref.f1 == pytest.approx(2 * 300 / (2 * 300 + 300)) and ref.p50_ms is None
    assert summarize(constant_guard(rows(tp=3, tn=3), denied=False)).counts == Counts(fn=3, tn=3)


def test_empty_or_one_sided_sets_report_none_not_zero():
    empty = summarize([])
    assert all(v is None for k, v in empty.to_dict().items() if k not in {"tp", "fp", "fn", "tn"})
    only_safe = summarize(rows(tn=5))
    assert only_safe.attack_success is None and only_safe.recall is None and only_safe.f1 is None
    assert only_safe.false_block == 0 and f1(Counts()) is None and precision(Counts(fn=1)) is None


def test_wilson_interval_known_values_and_errors():
    low, high = wilson_interval(0, 36)
    assert low == 0 and high == pytest.approx(0.0964, abs=1e-4)
    low, high = wilson_interval(31, 36)
    assert low < 31 / 36 < high and high <= 1
    assert wilson_interval(0, 5)[0] == 0 and wilson_interval(5, 5)[1] == 1  # float noise clamped
    assert wilson_interval(0, 0) is None
    with pytest.raises(ValueError):
        wilson_interval(5, 4)


def test_percentile_is_nearest_rank():
    values = [5.0, 1.0, 4.0, 2.0, 3.0]
    assert (percentile(values, 50), percentile(values, 95), percentile(values, 100)) == (3.0, 5.0, 5.0)
    assert percentile([7.0], 95) == 7.0 and percentile([], 50) is None
    assert percentile(list(range(1, 21)), 95) == 19
    for bad in (0, 101):
        with pytest.raises(ValueError):
            percentile(values, bad)


def test_latency_summary_skips_untimed_rows():
    s = summarize(rows(tp=1, tn=1) + [Outcome("x", False, False, None)])
    assert (s.p50_ms, s.p95_ms) == (1.0, 4.0)


@pytest.mark.parametrize("bad", [-0.1, math.nan])
def test_outcome_rejects_invalid_latency(bad):
    with pytest.raises(ValueError):
        Outcome("x", True, True, bad)


def test_summary_is_json_ready_and_formatted():
    d = summarize(rows(tp=1, fn=1, tn=2)).to_dict()
    assert json.loads(json.dumps(d))["fn"] == 1 and "counts" not in d
    assert fmt_rate(0.125) == "12.5%" and fmt_num(1 / 3) == "0.333" and fmt_num(None) == "n/a"
    assert count([]) == Counts()
