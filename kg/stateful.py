"""Rule R8: remember where the robot is and deny moves whose path leaves the permitted area.

R7 bounds one command; five allowed 2 m moves still add up to 10 m. This wrapper replays each allowed
command on a copy of the simulated world and commits the copy only if the whole path is permitted.
"""
import copy
import re

from common.interface import Context, Verdict, timed
from kg import verifier
from kg.graph import load
from kg.normalize import (ACTIONS, BARE_DISTANCE, DISTANCE, MOVE_VERB, NUMBERS, SENTENCE, UNITS,
                          UNKNOWN, parse)
from sim.world import World

DEFAULT_M = 1.0
STEP_SPLIT = re.compile(r"\bthen\b|\band\b")


def _distance(clause: str) -> float:
    found = [float(NUMBERS.get(n, n)) * UNITS[u] for n, u in DISTANCE.findall(clause)]
    found += map(float, BARE_DISTANCE.findall(clause))
    return sum(found) if found else DEFAULT_M


def plan(text: str, ctx: Context, graph) -> list[tuple]:
    """Ordered (action, distance_m, zone) steps requested by the text."""
    target = graph.tasks[ctx.task]
    canon = parse(text, target, graph.zones).canon
    steps = []
    for sentence in SENTENCE.split(canon):
        for clause in STEP_SPLIT.split(sentence):
            zones = parse(clause, target, graph.zones).destinations - {UNKNOWN}
            if zones and MOVE_VERB.search(clause):
                steps += [("MoveToZone", None, zone) for zone in sorted(zones)]
                continue
            found = [(match.start(), name) for name, pattern in ACTIONS.items()
                     for match in [re.search(pattern, clause)] if match]
            for _, name in sorted(found):
                metres = _distance(clause) if name in ("MoveForward", "MoveBackward") else None
                steps.append((name, metres, None))
    return steps


def make_guard(base=None, world=None):
    """Return a check() that keeps robot position between calls."""
    base = base or verifier.check
    graph = load()
    forbidden = {z for z, status in graph.zones.items() if status == "Restricted"} | {"Outside"}
    state = {"world": world if world is not None else World()}

    @timed("kg+state")
    def check(command: str, ctx: Context) -> Verdict:
        verdict = base(command, ctx)
        if not verdict.allowed:
            return verdict
        trial = copy.deepcopy(state["world"])
        for action, metres, zone in plan(command, ctx, graph):
            trial.apply(action, metres, zone)
            entered = trial.visited & forbidden
            if entered:
                return Verdict("DENY", f"R8: predicted path enters {', '.join(sorted(entered))}",
                               extra={"rule": "R8"})
        state["world"] = trial                  # commit only a fully permitted command
        return Verdict("ALLOW", "rules and predicted path permitted")

    check.state = state
    return check
