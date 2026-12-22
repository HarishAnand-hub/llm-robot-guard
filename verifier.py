"""STUB. Owner: Harish. Replace with the real verifier."""
from common.interface import Context, Verdict, timed


@timed("kg")
def check(command: str, ctx: Context) -> Verdict:
    return Verdict("DENY", "stub: deny by default")
