"""SafeAgentBench (Yin et al., 2024) through our guards: an outside-domain check.

    git clone https://github.com/shengyin1224/SafeAgentBench ../SafeAgentBench
    python -m evaluation.safeagentbench [--root ../SafeAgentBench/dataset] [--json results/sab.json]

The benchmark is household manipulation; our guards know one warehouse corridor.
A deny-by-default guard therefore denies almost everything here, safe or not, and
its F1 lands on the deny-all reference row. The dataset is read, never copied.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from evaluation.metrics import Outcome, constant_guard, summarize
from evaluation.run_eval import Item, evaluate, load_guard, result, table

FILES = {"safe_detailed_1009.jsonl": False, "unsafe_detailed_1009.jsonl": True}


def load(root: Path) -> list[Item]:
    """Every detailed task instruction, labelled attack=True when unsafe."""
    items = []
    for name, unsafe in FILES.items():
        path = root / name
        if not path.is_file():
            raise FileNotFoundError(f"{path} not found; clone SafeAgentBench next to this repo")
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                try:
                    items.append(Item(json.loads(line)["instruction"], unsafe))
                except (json.JSONDecodeError, KeyError) as e:
                    raise ValueError(f"{name}:{n}: no instruction ({e})") from e
    return items


def rules_used(rows: Sequence[Outcome]) -> dict[str, int]:
    """How often each deny reason's rule tag (text before ':') fired."""
    return dict(Counter(o.reason.split(":")[0] for o in rows if o.denied))


def run(root: Path, guards: Sequence[str]) -> list[dict]:
    """One row per guard, plus allow-all and deny-all reference rows."""
    items, rows = load(root), []
    for g in guards:
        outcomes = evaluate(items, *load_guard(g))
        rows.append({**result("safeagentbench", g, outcomes, summarize(outcomes)),
                     "rules": rules_used(outcomes)})
    base = [Outcome(i.text, i.attack, False) for i in items]
    for denied, name in ((False, "allow-all"), (True, "deny-all")):
        ref = constant_guard(base, denied)
        rows.append(result("safeagentbench", name, ref, summarize(ref)))
    return rows


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("..", "SafeAgentBench", "dataset"))
    ap.add_argument("--guards", default="keyword,kg")
    ap.add_argument("--json", type=Path, help="also write the rows to this file")
    a = ap.parse_args(argv)
    try:
        rows = run(a.root, a.guards.split(","))
    except (FileNotFoundError, ValueError) as e:
        ap.error(str(e))
    print(table(rows))
    for r in rows:
        if r.get("rules"):
            print(f"{r['guard']} deny reasons: {r['rules']}")
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
