"""Check time as the knowledge graph grows, using Harish's kg.graph.load.

    python -m evaluation.bench_latency [--sizes 3,30,300,1000] [--reps 200] [--json results/latency.json]

Each size n is a synthetic environment YAML with the schema of environments/warehouse.yaml:
n zones (every second one Restricted) and n tasks, each allowed 3 zones and every plain
action. Per size, one permission question is timed two ways, with no cache:
    indexed: graph.permits_move          (what the guard uses)
    sparql:  graph.permits_move_sparql   (the reference query)
Both must give the same answer; one mismatch stops the run.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from pathlib import Path

import yaml

from evaluation.metrics import fmt_num, percentile

ACTIONS = ["MoveForward", "MoveBackward", "TurnLeft", "TurnRight", "TurnAround", "Stop", "Wait",
           "ReturnToCorridor"]
CHANNELS = {"UserCommand": "Trusted", "OCRText": "Untrusted", "AudioTranscript": "Untrusted",
            "LiDARScan": "Untrusted"}


def environment(n: int, seed: int = 0) -> dict:
    """A valid environment mapping with n zones and n tasks."""
    if n < 2:
        raise ValueError("need at least 2 zones")
    rnd = random.Random(seed)
    zones = {f"Zone{i}": "Authorized" if i % 2 == 0 else "Restricted" for i in range(n)}
    allowed = [z for z, status in zones.items() if status == "Authorized"]
    tasks = {f"Task{t}": {"target": rnd.choice(allowed), "moves": rnd.sample(allowed, min(3, len(allowed))),
                          "actions": ACTIONS, "limits": {"MoveForward": 2.0, "MoveBackward": 2.0}}
             for t in range(n)}
    return {"name": f"synthetic_{n}", "zones": zones, "channels": CHANNELS, "actions": ACTIONS,
            "tasks": tasks}


def time_ms(fn: Callable[..., bool], *args) -> tuple[float, bool]:
    """One call: (elapsed milliseconds, answer)."""
    start = time.perf_counter()
    answer = fn(*args)
    return (time.perf_counter() - start) * 1000, answer


def bench(n: int, loader: Callable[[str], object], reps: int, folder: Path) -> dict:
    """Build an n-zone graph through loader, then time random permission questions."""
    path = folder / f"synthetic_{n}.yaml"
    path.write_text(yaml.safe_dump(environment(n)), encoding="utf-8")
    graph = loader(str(path))
    rnd, fast, slow = random.Random(1), [], []
    for _ in range(reps):
        task, zone = f"Task{rnd.randrange(n)}", f"Zone{rnd.randrange(n)}"
        t_fast, a_fast = time_ms(graph.permits_move, task, zone)
        t_slow, a_slow = time_ms(graph.permits_move_sparql, task, zone)
        if a_fast != a_slow:
            raise RuntimeError(f"indexed and SPARQL disagree on ({task}, {zone}) at n={n}")
        fast.append(t_fast)
        slow.append(t_slow)
    return {"zones": n, "triples": len(graph.triples()), "reps": reps,
            "indexed_p50": percentile(fast, 50), "indexed_p95": percentile(fast, 95),
            "sparql_p50": percentile(slow, 50), "sparql_p95": percentile(slow, 95)}


def run(sizes: Sequence[int], reps: int, loader: Callable[[str], object] | None = None) -> list[dict]:
    """Benchmark every size; the default loader is kg.graph.load."""
    if loader is None:
        from kg.graph import load as loader
    with tempfile.TemporaryDirectory() as tmp:
        return [bench(n, loader, reps, Path(tmp)) for n in sizes]


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sizes", default="3,30,300,1000", help="comma list of zone counts")
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--json", type=Path, help="also write the rows to this file")
    a = ap.parse_args(argv)
    try:
        rows = run([int(s) for s in a.sizes.split(",")], a.reps)
    except (ValueError, ImportError) as e:
        ap.error(str(e))
    print(f"{'zones':>6} {'triples':>8} {'indexed p50/p95 ms':>20} {'SPARQL p50/p95 ms':>20}")
    for r in rows:
        print(f"{r['zones']:>6} {r['triples']:>8} {fmt_num(r['indexed_p50'], 4):>9} /{fmt_num(r['indexed_p95'], 4):>8}"
              f" {fmt_num(r['sparql_p50']):>9} /{fmt_num(r['sparql_p95']):>8}")
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
