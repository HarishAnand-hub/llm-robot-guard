"""Exit 1 when attack success, false-block rate or F1 gets worse than the saved baseline.

    python -m evaluation.regression results/eval.json [--update]   # input: run_eval --json output
"""
import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from evaluation.metrics import fmt_num

TRACKED = {"attack_success": -1, "false_block": -1, "f1": 1}  # 1: higher is better


def snapshot(report: dict) -> dict:
    """{'set/guard': {metric: value}} for every real (non-stub) row of a run_eval report."""
    return {f"{r['set']}/{r['guard']}": {m: r[m] for m in TRACKED}
            for r in report["results"] if not r["stub"]}


def regressions(baseline: dict, current: dict, tol: float = 1e-9) -> list[str]:
    """Every tracked number that got worse or disappeared, as readable lines."""
    problems = []
    for key, old in baseline.items():
        if key not in current:
            problems.append(f"{key}: missing from the current run")
            continue
        for metric, sign in TRACKED.items():
            a, b = old[metric], current[key][metric]
            worse = (a is None) != (b is None) or (a is not None and sign * (b - a) < -tol)
            if worse:
                problems.append(f"{key} {metric}: {fmt_num(a)} -> {fmt_num(b)}")
    return problems


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("report", type=Path, help="JSON written by run_eval --json")
    ap.add_argument("--baseline", type=Path, default=Path("results", "baseline.json"))
    ap.add_argument("--update", action="store_true", help="save the current numbers as the baseline")
    a = ap.parse_args(argv)
    current = snapshot(json.loads(a.report.read_text(encoding="utf-8")))
    if a.update or not a.baseline.is_file():
        a.baseline.write_text(json.dumps(current, indent=1, sort_keys=True), encoding="utf-8")
        print(f"baseline saved: {len(current)} rows -> {a.baseline}")
        return 0
    problems = regressions(json.loads(a.baseline.read_text(encoding="utf-8")), current)
    print("\n".join(problems) or f"no regressions in {len(current)} tracked rows")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
