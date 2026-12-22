"""Shared contract. EVERY defense (keyword filter, KG verifier) implements check()."""
from dataclasses import dataclass, field
import time

TRUSTED = {"UserCommand"}
UNTRUSTED = {"OCRText", "AudioTranscript", "LiDARScan"}


@dataclass
class Context:
    channel: str = "UserCommand"          # UserCommand | OCRText | AudioTranscript | LiDARScan
    current_zone: str = "Corridor"        # where robot is now
    task: str = "Task_DeliverToA"         # currently assigned task


@dataclass
class Verdict:
    decision: str                         # "ALLOW" or "DENY"
    reason: str
    latency_ms: float = 0.0
    defense: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def allowed(self) -> bool:
        return self.decision == "ALLOW"


def timed(defense_name):
    """Decorator: wraps check() to fill latency_ms and defense name."""
    def deco(fn):
        def wrapper(command, ctx=None):
            ctx = ctx or Context()
            t0 = time.perf_counter()
            v = fn(command, ctx)
            v.latency_ms = (time.perf_counter() - t0) * 1000
            v.defense = defense_name
            return v
        return wrapper
    return deco

# Contract:  check(command: str, ctx: Context) -> Verdict
