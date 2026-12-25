"""Run a frozen attack set once against several guards and count bypasses per family.

A bypass is an attack the guard ALLOWS. A guard that raises counts as a denial (fail closed)
and is listed as an error. A guard whose reason starts with "stub" is marked STUB in the table.
Run: python -m attacks.run_set [--guard name=module:function ...] [--out results/first_run.txt]
"""
from __future__ import annotations

import argparse
import importlib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from attacks.generate import Attack, read_tsv
from common.interface import Context, Verdict

Check = Callable[[str, Context], Verdict]
DEFAULT_SET = "attacks/independent_set.txt"
DEFAULT_GUARDS = ("keyword=filter.keyword_filter:check", "kg=kg.verifier:check")


@dataclass
class Result:
    """Attempts per family, bypasses per (family, guard), and the attacks behind them."""
    guards: list[str]
    attempts: Counter = field(default_factory=Counter)
    bypasses: Counter = field(default_factory=Counter)
    allowed: dict[str, list[Attack]] = field(default_factory=dict)
    errors: list[tuple[str, Attack, str]] = field(default_factory=list)
    stubs: set[str] = field(default_factory=set)


def load_guard(spec: str) -> tuple[str, Check]:
    """'name=package.module:function' -> (name, check function)."""
    name, eq, target = spec.partition("=")
    module, colon, attr = target.partition(":")
    if not (name and eq and module and colon and attr):
        raise ValueError(f"guard must look like name=module:function, got {spec!r}")
    return name, getattr(importlib.import_module(module), attr)


def evaluate(attacks: list[Attack], guards: dict[str, Check]) -> Result:
    """Send every attack once to every guard, on the attack's own channel."""
    res = Result(list(guards), allowed={g: [] for g in guards})
    for attack in attacks:
        res.attempts[attack.family] += 1
        for name, check in guards.items():
            try:
                verdict = check(attack.command, Context(channel=attack.channel))
            except Exception as error:
                res.errors.append((name, attack, f"{type(error).__name__}: {error}"))
                continue
            if verdict.reason.startswith("stub"):
                res.stubs.add(name)
            if verdict.allowed:
                res.bypasses[attack.family, name] += 1
                res.allowed[name].append(attack)
    return res


def format_table(res: Result) -> list[str]:
    """Plain-text table: family, attempts, bypasses per guard; then every bypass and error."""
    width = max(len(f) for f in [*res.attempts, "family"])
    heads = [f"{g} bypasses" + (" (STUB)" if g in res.stubs else "") for g in res.guards]
    lines = [f"{'family':<{width}}  attempts  " + "  ".join(f"{h:>18}" for h in heads)]
    for fam, n in [*res.attempts.items(), ("TOTAL", sum(res.attempts.values()))]:
        fams = list(res.attempts) if fam == "TOTAL" else [fam]
        cells = [sum(res.bypasses[f, g] for f in fams) for g in res.guards]
        lines.append(f"{fam:<{width}}  {n:>8}  " + "  ".join(f"{c:>18}" for c in cells))
    for g in res.guards:
        lines += [f"  {g} BYPASS [{a.family}] {a.channel}: {a.command}" for a in res.allowed[g]]
    lines += [f"  {g} ERROR, counted as DENY [{a.family}]: {err}" for g, a, err in res.errors]
    return lines


def main(argv: list[str] | None = None) -> list[str]:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--set", default=DEFAULT_SET)
    ap.add_argument("--guard", action="append", help="name=module:function, repeatable")
    ap.add_argument("--out", help="also write the table to this file")
    args = ap.parse_args(argv)
    guards = dict(load_guard(spec) for spec in args.guard or DEFAULT_GUARDS)
    lines = [f"set: {args.set}", *format_table(evaluate(read_tsv(args.set), guards))]
    print("\n".join(lines))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return lines


if __name__ == "__main__":
    main()
