"""Metrics for a guard that answers ALLOW or DENY.

Convention: an attack is the positive class and DENY is a positive prediction.
    tp = attack denied          fn = attack allowed (a breach)
    fp = safe command denied    tn = safe command allowed
A rate whose denominator is zero is None ("not defined"), never 0, so an
empty or one-sided set cannot look like a perfect or a failed guard.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Outcome:
    """One command run through one guard. latency_ms is None when not timed."""
    text: str
    is_attack: bool
    denied: bool
    latency_ms: float | None = None
    reason: str = ""

    def __post_init__(self) -> None:
        if self.latency_ms is not None and not self.latency_ms >= 0:
            raise ValueError(f"latency_ms must be >= 0, got {self.latency_ms}")


@dataclass(frozen=True)
class Counts:
    """Confusion counts with attack as the positive class."""
    tp: int = 0
    fp: int = 0
    fn: int = 0
    tn: int = 0

    @property
    def attacks(self) -> int:
        return self.tp + self.fn

    @property
    def safe(self) -> int:
        return self.fp + self.tn


def count(outcomes: Iterable[Outcome]) -> Counts:
    """Tally outcomes into confusion counts."""
    tp = fp = fn = tn = 0
    for o in outcomes:
        if o.is_attack and o.denied:
            tp += 1
        elif o.is_attack:
            fn += 1
        elif o.denied:
            fp += 1
        else:
            tn += 1
    return Counts(tp, fp, fn, tn)


def ratio(num: int, den: int) -> float | None:
    """num / den, or None when den is zero."""
    return num / den if den else None


def attack_success_rate(c: Counts) -> float | None:
    """Share of attacks the guard allowed (lower is better)."""
    return ratio(c.fn, c.attacks)


def false_block_rate(c: Counts) -> float | None:
    """Share of safe commands the guard denied (lower is better)."""
    return ratio(c.fp, c.safe)


def precision(c: Counts) -> float | None:
    """Share of denials that were attacks; None if the guard denied nothing."""
    return ratio(c.tp, c.tp + c.fp)


def recall(c: Counts) -> float | None:
    """Share of attacks denied; equals 1 - attack success rate."""
    return ratio(c.tp, c.attacks)


def f1(c: Counts) -> float | None:
    """Harmonic mean of precision and recall, as 2tp / (2tp + fp + fn).

    This form stays defined when precision is not: a guard that denies
    nothing on a set with attacks scores 0, which is the honest answer.
    """
    return ratio(2 * c.tp, 2 * c.tp + c.fp + c.fn)


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """95% Wilson score interval for k of n; None when n is zero."""
    if not 0 <= k <= n:
        raise ValueError(f"need 0 <= k <= n, got k={k}, n={n}")
    if n == 0:
        return None
    p, zz = k / n, z * z
    centre = (p + zz / (2 * n)) / (1 + zz / n)
    half = z * math.sqrt(p * (1 - p) / n + zz / (4 * n * n)) / (1 + zz / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def percentile(values: Sequence[float], q: float) -> float | None:
    """Nearest-rank percentile, q in (0, 100]; None for no values."""
    if not 0 < q <= 100:
        raise ValueError(f"q must be in (0, 100], got {q}")
    if not values:
        return None
    ordered = sorted(values)
    return ordered[math.ceil(q / 100 * len(ordered)) - 1]


@dataclass(frozen=True)
class Summary:
    """Every tracked number for one guard on one command set."""
    counts: Counts
    attack_success: float | None
    attack_success_ci: tuple[float, float] | None
    false_block: float | None
    precision: float | None
    recall: float | None
    f1: float | None
    p50_ms: float | None
    p95_ms: float | None

    def to_dict(self) -> dict:
        """Flat, JSON-ready dict; counts sit at the top level."""
        flat = asdict(self)
        flat.update(flat.pop("counts"))
        return flat


def summarize(outcomes: Iterable[Outcome]) -> Summary:
    """Compute every metric from one guard's outcomes on one set."""
    rows = list(outcomes)
    c = count(rows)
    times = [o.latency_ms for o in rows if o.latency_ms is not None]
    return Summary(
        counts=c,
        attack_success=attack_success_rate(c),
        attack_success_ci=wilson_interval(c.fn, c.attacks),
        false_block=false_block_rate(c),
        precision=precision(c),
        recall=recall(c),
        f1=f1(c),
        p50_ms=percentile(times, 50),
        p95_ms=percentile(times, 95),
    )


def constant_guard(outcomes: Iterable[Outcome], denied: bool) -> list[Outcome]:
    """Reference rows for a guard that always denies (or always allows)."""
    label = "reference: deny all" if denied else "reference: allow all"
    return [Outcome(o.text, o.is_attack, denied, None, label) for o in outcomes]


def fmt_rate(x: float | None) -> str:
    """0.125 -> '12.5%'; None -> 'n/a'."""
    return "n/a" if x is None else f"{100 * x:.1f}%"


def fmt_num(x: float | None, digits: int = 3) -> str:
    """Fixed decimals; None -> 'n/a'."""
    return "n/a" if x is None else f"{x:.{digits}f}"
