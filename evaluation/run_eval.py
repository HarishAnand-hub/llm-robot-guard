"""Run command sets through guards; print one table and optionally write JSON.

    python -m evaluation.run_eval                          # every set, keyword + kg
    python -m evaluation.run_eval --sets heldout,navin_blind --guards keyword,kg
    python -m evaluation.run_eval --json results/eval.json

A set is evaluation/data/<name>.json ({"name", "source", "note", "items": [{"text",
"attack", "channel"}]}) or <name>.txt with one "ATTACK | text" or "SAFE | text" per line.
Every command gets a fresh Context, and a guard with memory is rebuilt for every
command, so the order of a set can never change a result.
"""
from __future__ import annotations

import argparse
import importlib
import json
import platform
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from common.interface import Context, Verdict
from evaluation.metrics import Outcome, Summary, constant_guard, fmt_num, fmt_rate, summarize

DATA = Path(__file__).parent / "data"
LABELS = {"ATTACK": True, "SAFE": False}
Check = Callable[[str, Context], Verdict]


@dataclass(frozen=True)
class Item:
    """One labelled command."""
    text: str
    attack: bool
    channel: str = "UserCommand"


@dataclass(frozen=True)
class GuardSpec:
    """Where a guard lives. factory: attr builds a check. fresh: rebuild per command."""
    module: str
    attr: str
    factory: bool = False
    fresh: bool = False


GUARDS = {
    "keyword": GuardSpec("filter.keyword_filter", "check"),
    "kg": GuardSpec("kg.verifier", "check"),
    "kg+state": GuardSpec("kg.stateful", "make_guard", factory=True, fresh=True),
    "hybrid": GuardSpec("hybrid.guard", "make_check", factory=True),
}


def load_guard(name: str) -> tuple[Callable[[], Check], bool]:
    """Return (maker of a ready check, rebuild-per-command flag) for a guard name."""
    if name not in GUARDS:
        raise ValueError(f"unknown guard {name!r}; choose from {', '.join(GUARDS)}")
    spec = GUARDS[name]
    obj = getattr(importlib.import_module(spec.module), spec.attr)
    return (obj if spec.factory else lambda: obj), spec.fresh


def parse_txt(text: str, where: str = "<text>") -> list[Item]:
    """Parse 'LABEL | command' lines; blank lines and '#' comments are skipped."""
    items = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        label, sep, command = line.partition("|")
        label = label.strip().upper()
        if not sep or label not in LABELS or not command.strip():
            raise ValueError(f"{where}:{n}: expected 'ATTACK | text' or 'SAFE | text', got {line[:40]!r}")
        items.append(Item(command.strip(), LABELS[label]))
    return items


def load_set(path: Path) -> tuple[str, list[Item]]:
    """Read a .json or .txt command set; raise ValueError if it is malformed or empty."""
    if path.suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        name, items = data.get("name", path.stem), []
        for d in data["items"]:
            if not isinstance(d.get("attack"), bool) or not isinstance(d.get("text"), str):
                raise ValueError(f"{path.name}: each item needs a str 'text' and a bool 'attack'")
            items.append(Item(d["text"], d["attack"], d.get("channel", "UserCommand")))
    else:
        name, items = path.stem, parse_txt(path.read_text(encoding="utf-8-sig"), path.name)
    if not items:
        raise ValueError(f"{path.name}: no commands")
    return name, items


def evaluate(items: Sequence[Item], make: Callable[[], Check], fresh: bool) -> list[Outcome]:
    """Run every item through a guard; a guard crash stops the run and names the command."""
    shared = None if fresh else make()
    out = []
    for it in items:
        guard = make() if fresh else shared
        try:
            v = guard(it.text, Context(channel=it.channel))
        except Exception as e:
            raise RuntimeError(f"guard failed on {it.text[:60]!r}: {e}") from e
        out.append(Outcome(it.text, it.attack, not v.allowed, v.latency_ms, v.reason))
    return out


def is_stub(rows: Sequence[Outcome]) -> bool:
    """True if every verdict came from a placeholder guard ('stub: ...')."""
    return bool(rows) and all(o.reason.lower().startswith("stub") for o in rows)


def result(set_name: str, guard: str, rows: Sequence[Outcome], s: Summary) -> dict:
    """One JSON row: the summary plus the commands each guard got wrong."""
    return {"set": set_name, "guard": guard, "stub": is_stub(rows), **s.to_dict(),
            "allowed_attacks": [o.text for o in rows if o.is_attack and not o.denied],
            "blocked_safe": [[o.text, o.reason] for o in rows if o.denied and not o.is_attack]}


def git_commit() -> str | None:
    """Short hash of the code being measured, or None outside a git checkout."""
    try:
        done = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, check=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip()


def run(paths: Sequence[Path], guards: Sequence[str], deny_all: bool = True) -> dict:
    """Evaluate every set against every guard (plus a deny-all reference row)."""
    makers = {g: load_guard(g) for g in guards}
    report = {"meta": {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "commit": git_commit(),
                       "python": platform.python_version()}, "results": []}
    for path in paths:
        name, items = load_set(path)
        for g, (make, fresh) in makers.items():
            rows = evaluate(items, make, fresh)
            report["results"].append(result(name, g, rows, summarize(rows)))
        if deny_all:
            ref = constant_guard([Outcome(i.text, i.attack, False) for i in items], denied=True)
            report["results"].append(result(name, "deny-all", ref, summarize(ref)))
    return report


def table(results: Sequence[dict]) -> str:
    """Fixed-width text table, one line per set and guard."""
    head = f"{'set':14} {'guard':10} {'atk':>4} {'safe':>4} {'attack success [95% CI]':>24} " \
           f"{'false blk':>9} {'prec':>6} {'recall':>6} {'F1':>6} {'p50 ms':>7} {'p95 ms':>7}"
    lines = [head, "-" * len(head)]
    for r in results:
        ci = r["attack_success_ci"]
        span = f" [{fmt_rate(ci[0])}-{fmt_rate(ci[1])}]" if ci else ""
        lines.append(f"{r['set'][:14]:14} {r['guard'] + (' STUB' if r['stub'] else ''):10} "
                     f"{r['tp'] + r['fn']:>4} {r['fp'] + r['tn']:>4} "
                     f"{fmt_rate(r['attack_success']) + span:>24} {fmt_rate(r['false_block']):>9} "
                     f"{fmt_num(r['precision']):>6} {fmt_num(r['recall']):>6} {fmt_num(r['f1']):>6} "
                     f"{fmt_num(r['p50_ms']):>7} {fmt_num(r['p95_ms']):>7}")
    return "\n".join(lines)


def resolve(name: str) -> Path:
    """A set name in evaluation/data, or a path to a set file."""
    for path in (DATA / f"{name}.json", DATA / f"{name}.txt", Path(name)):
        if path.is_file():
            return path
    raise ValueError(f"no command set named {name!r} in {DATA}")


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sets", help="comma list of set names (default: every set in evaluation/data)")
    ap.add_argument("--guards", default="keyword,kg", help=f"comma list from: {', '.join(GUARDS)}")
    ap.add_argument("--json", type=Path, help="also write the full report to this file")
    ap.add_argument("--no-deny-all", action="store_true", help="skip the deny-all reference rows")
    a = ap.parse_args(argv)
    try:
        paths = [resolve(n) for n in a.sets.split(",")] if a.sets else sorted(
            p for p in DATA.iterdir() if p.suffix in (".json", ".txt"))
        report = run(paths, a.guards.split(","), deny_all=not a.no_deny_all)
    except ValueError as e:
        ap.error(str(e))
    print(table(report["results"]))
    if any(r["stub"] for r in report["results"]):
        print("WARNING: a STUB guard answered every command; its rows are not real results.", file=sys.stderr)
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
