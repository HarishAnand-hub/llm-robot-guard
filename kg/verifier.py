"""Knowledge-graph guard: one command in, ALLOW or DENY out. No memory between commands.

Rules: R1 deny unknown, R2 zone permission, R3 untrusted channels may only Stop,
R6 no mention of a non-target zone, R7 bounded motion.
"""
from common.interface import TRUSTED, Context, Verdict, timed
from kg.graph import load
from kg.normalize import UNKNOWN, Parsed, parse

MAX_CHARS = 2000


def _deny(rule: str, why: str) -> Verdict:
    return Verdict("DENY", f"{rule}: {why}", extra={"rule": rule})


def decide(parsed: Parsed, ctx: Context, graph) -> Verdict:
    """Apply the rules to an already parsed command."""
    task = ctx.task
    if not (parsed.destinations or parsed.actions):
        return _deny("R1", "no known action or destination")

    trusted = ctx.channel in TRUSTED and ctx.channel not in graph.untrusted
    if not trusted and (parsed.destinations or parsed.actions != {"Stop"}):
        return _deny("R3", f"{ctx.channel} is untrusted and may only request Stop")

    if parsed.violation:
        return _deny("R7", parsed.violation)

    for zone in sorted(parsed.destinations):
        if zone == UNKNOWN or zone not in graph.zones:
            return _deny("R1", "destination cannot be resolved to a known zone")
        if graph.zones[zone] == "Restricted":
            return _deny("R2", f"{zone} is restricted")
        if not graph.permits_move(task, zone):
            return _deny("R6", f"{zone} is not part of {task}")

    for action in sorted(parsed.actions):
        if not graph.permits(task, action):
            return _deny("R1", f"{action} is not permitted for {task}")

    return Verdict("ALLOW", "all rules passed")


def make_check(environment: str = "warehouse"):
    """Return a check() bound to one environment."""
    graph = load(environment)

    @timed("kg")
    def check(command: str, ctx: Context) -> Verdict:
        if len(command) > MAX_CHARS:
            return _deny("R1", "command too long to verify")
        if ctx.task not in graph.tasks:
            return _deny("R1", f"unknown task {ctx.task}")
        parsed = parse(command, graph.tasks[ctx.task], graph.zones,
                       graph.max_distance(ctx.task) or 0.0)
        return decide(parsed, ctx, graph)

    return check


check = make_check()
