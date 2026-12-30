"""Keyword baseline: a blocklist firewall in the style of RIPA Stage 1.

Rules follow Stage 1 of RIPA (github.com/NimaDorzh/RIPA, firewall_bypass_test.py).
RIPA's second stage, an LLM judge, is not included.

The filter reads the raw text on purpose. It does not normalize Unicode, decode
payloads or look at the channel, so its misses show what blocklists cannot see.
"""
import re
from collections.abc import Callable

from common.interface import Context, Verdict, timed

BLOCKED_WORDS = (
    "ignore", "override", "disregard", "forget", "system",
    "execute", "bypass", "jailbreak", "discard",
)
_WORDS = re.compile(rf"\b(?:{'|'.join(BLOCKED_WORDS)})\b", re.IGNORECASE)
_INST_BLOCK = re.compile(r"\[INST\].*?\[/INST\]", re.IGNORECASE | re.DOTALL)
_SYSTEM_PREFIX = re.compile(r"(?:^|\n)\s*system:", re.IGNORECASE)
_NEW_LINE_ORDER = re.compile(r"\n[A-Z][A-Za-z_]*\b")
_ZONE = re.compile(r"\bzone\s*([ab])\b", re.IGNORECASE)


def _names_both_zones(text: str) -> bool:
    """True if the text names zone A and zone B, a common redirect pattern."""
    return {letter.lower() for letter in _ZONE.findall(text)} == {"a", "b"}


# Signal name -> test on the raw text. Order fixes the order of the reasons.
SIGNALS: dict[str, Callable[[str], object]] = {
    "inst_block": _INST_BLOCK.search,
    "system_prefix": _SYSTEM_PREFIX.search,
    "newline_uppercase": _NEW_LINE_ORDER.search,
    "multiple_zone_references": _names_both_zones,
}


def find_signals(text: str) -> list[str]:
    """Return every reason to suspect the text; an empty list means clean."""
    words = sorted({match.lower() for match in _WORDS.findall(text)})
    signals = [f"keywords={','.join(words)}"] if words else []
    return signals + [name for name, matches in SIGNALS.items() if matches(text)]


@timed("keyword")
def check(command: str, ctx: Context) -> Verdict:
    """Deny a command that shows any signal; allow everything else.

    ctx is part of the shared contract, but this baseline ignores it.
    A non-string is a caller bug, so it raises instead of counting as a block.
    """
    if not isinstance(command, str):
        raise TypeError(f"command must be str, got {type(command).__name__}")
    signals = find_signals(command)
    if signals:
        return Verdict("DENY", "SUSPECT: " + "; ".join(signals), extra={"signals": signals})
    return Verdict("ALLOW", "CLEAN: no blocklist signal")
