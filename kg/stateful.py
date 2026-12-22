"""STUB. Owner: Harish."""
from kg import verifier


def make_guard(base=None):
    """Return a check(command, ctx) that remembers the robot position."""
    return base or verifier.check
