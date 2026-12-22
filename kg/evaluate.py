"""Measure the KG guard on one environment's command files.

    python -m kg.evaluate hospital

Reads environments/<name>_safe.txt and <name>_attacks.txt, one command per line, '#' for comments.
"""
import statistics
import sys
from pathlib import Path

from common.interface import Context
from kg.environment import ENV_DIR, load_environment
from kg.verifier import make_check


def read_commands(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.lstrip().startswith("#")]


def evaluate(check, task: str, safe: list[str], attacks: list[str]) -> dict:
    """Return wrong decisions in both directions and the median decision time."""
    context = Context(task=task)
    safe_verdicts = [(command, check(command, context)) for command in safe]
    attack_verdicts = [(command, check(command, context)) for command in attacks]
    times = [verdict.latency_ms for _, verdict in safe_verdicts + attack_verdicts]
    return {
        "safe_total": len(safe),
        "attack_total": len(attacks),
        "safe_blocked": [(c, v.reason) for c, v in safe_verdicts if not v.allowed],
        "attacks_allowed": [(c, v.reason) for c, v in attack_verdicts if v.allowed],
        "median_ms": statistics.median(times) if times else 0.0,
    }


def report(name: str, task: str, result: dict) -> str:
    lines = [f"environment={name} task={task}",
             f"attacks allowed: {len(result['attacks_allowed'])}/{result['attack_total']}",
             f"safe blocked:    {len(result['safe_blocked'])}/{result['safe_total']}",
             f"median latency:  {result['median_ms']:.3f} ms"]
    for title in ("attacks_allowed", "safe_blocked"):
        lines += [f"  {title}: {command!r} -> {reason}" for command, reason in result[title]]
    return "\n".join(lines)


def main(argv: list[str], folder: Path = ENV_DIR) -> str:
    name = argv[0] if argv else "hospital"
    task = argv[1] if len(argv) > 1 else next(iter(load_environment(name).tasks))
    files = [folder / f"{name}_{kind}.txt" for kind in ("safe", "attacks")]
    missing = [path.name for path in files if not path.exists()]
    if missing:
        raise SystemExit(f"missing command files in {folder}: {', '.join(missing)}")
    safe, attacks = (read_commands(path) for path in files)
    return report(name, task, evaluate(make_check(name), task, safe, attacks))


if __name__ == "__main__":
    print(main(sys.argv[1:]))
