"""STUB. Owner: Navin."""
from common.interface import Context, Verdict, timed


@timed("keyword")
def check(command: str, ctx: Context) -> Verdict:
    return Verdict("ALLOW", "stub: no rules yet")
