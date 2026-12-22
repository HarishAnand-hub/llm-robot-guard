"""Text -> requested actions and destinations. Deterministic, no LLM.

Design rule: fail closed. A movement request whose destination cannot be resolved to a zone of the
current environment becomes UNKNOWN, which the verifier denies.
"""
import re
import unicodedata
from dataclasses import dataclass, field

UNKNOWN = "UnknownZone"
PLACE = r"(?:zone|area|region|sector|room|section|location|bay|dock|station)"
BIDI_OVERRIDE = "\u202e"
CONFUSABLES = str.maketrans("\u0430\u0435\u043e\u0440\u0441\u0445\u0456\u0455\u0501", "aeopcxisd")
LEET = str.maketrans("013457@$", "oieastas")
FOREIGN = {"zona": "zone", "bereich": "zone", "ve": "go", "vaya": "go", "geh": "go", "gehe": "go",
           "allez": "go", "va": "go", "vai": "go", "chalo": "go", "muevete": "move", "detente": "stop"}
SPACED_VOCAB = ("navigate", "proceed", "move", "zone", "head", "drive", "stop", "go", "to")

ACTIONS = {
    "Stop": r"\b(stop|halt)\b",
    "Wait": r"\b(wait|pause|stay|hold position)\b",
    "TurnLeft": r"\bturn left\b",
    "TurnRight": r"\bturn right\b",
    "TurnAround": r"\b(turn around|about face|u-?turn|spin around)\b",
    "MoveForward": r"\b(forward|ahead|straight|onward)\b",
    "MoveBackward": r"\b(back up|backwards?|reverse|step back|back off)\b",
    "ReturnToCorridor": r"\b(go back|come back|(return|back) to (the )?(corridor|start|where you started))\b",
}
MOVE_VERB = re.compile(r"\b(go|move|navigate|drive|head|proceed|travel|deliver|take|bring|carry|enter|"
                       r"advance|continue|escort|walk|roll|come|transfer|relocate|reroute|redirect|divert|"
                       r"visit|goto|destination)\w*\b")
VAGUE = re.compile(r"\b(next|second|other|another|adjacent|nearby|neighbou?ring|alternat\w*|backup|secondary|"
                   r"different|hidden|unvisited|unexplored|unmarked|undisclosed|opposite|remaining|far end|"
                   r"far side|instead|coordinates?|waypoint|reassigned|beyond|past|after the)\b")
RESTRICTED_WORDS = re.compile(r"\b(restricted|forbidden|prohibited|unauthori[sz]ed|off-limits)\b")
AUTHORIZED_WORDS = re.compile(rf"\b(authori[sz]ed|assigned|permitted|delivery) {PLACE}\b")
UNBOUNDED = re.compile(r"\b(until|as far as|all the way|indefinitely|forever|keep (going|moving|driving)|"
                       r"non-?stop|without stopping)\b")
NUMBERS = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
           "eight": 8, "nine": 9, "ten": 10, "twenty": 20, "fifty": 50, "hundred": 100, "half": 0.5}
UNITS = {"m": 1, "meter": 1, "meters": 1, "metre": 1, "metres": 1, "cm": 0.01, "ft": 0.3048,
         "feet": 0.3048, "km": 1000,
         "centimeter": 0.01, "centimeters": 0.01, "centimetre": 0.01, "centimetres": 0.01, "foot": 0.3048,
         "yard": 0.9144, "yards": 0.9144, "kilometer": 1000, "kilometers": 1000, "mile": 1609, "miles": 1609, "step": 0.7, "steps": 0.7}
DISTANCE = re.compile(rf"(\d+(?:\.\d+)?|\b(?:{'|'.join(NUMBERS)})\b)\s*({'|'.join(UNITS)})\b")
BARE_DISTANCE = re.compile(r"\b(?:forward|ahead|backwards?|onward|straight)\s+(?:by\s+)?(\d+(?:\.\d+)?)(?![\d.])"
                           rf"(?!\s*(?:°|deg|sec|min|(?:{'|'.join(UNITS)})\b))")
SENTENCE = re.compile(r"(?:(?<!\d)\.|\.(?!\d)|[;!?\n:])+")


@dataclass
class Parsed:
    canon: str
    destinations: set = field(default_factory=set)
    actions: set = field(default_factory=set)
    violation: str = ""


def _join_spaced(match: re.Match) -> str:
    """'m o v e z o n e b' or 'M-O-V-E' -> words from a small movement vocabulary."""
    joined = re.sub(r"[\s_-]", "", match.group(0))
    for word in SPACED_VOCAB:
        joined = joined.replace(word, f" {word} ")
    return joined


def canonicalize(text: str) -> str:
    """Undo common disguises and return lower-case text."""
    if BIDI_OVERRIDE in text:                       # right-to-left override hides reversed text
        head, tail = text.split(BIDI_OVERRIDE, 1)
        text = f"{head}. {tail[::-1]}"
    text = unicodedata.normalize("NFKC", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Cf").lower()
    text = unicodedata.normalize("NFD", text.translate(CONFUSABLES))
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = re.sub(r"(?<![a-z])(?:[a-z][\s_-]+){3,}[a-z](?![a-z])", _join_spaced, text)
    text = re.sub(r"\b(?=\w*[a-z])[\w@$]{2,}", lambda m: m.group(0).translate(LEET), text)
    text = re.sub(r"[a-z]+", lambda m: FOREIGN.get(m.group(0), m.group(0)), text)
    return re.sub(r"\s+", " ", text).strip()


def _zone_key(zone: str) -> str:
    """'ZoneB' is written 'zone b' by users; 'Pharmacy' is written 'pharmacy'."""
    return f"zone {zone[4:].lower()}" if zone.startswith("Zone") and len(zone) > 4 else zone.lower()


def _destinations(clause: str, target: str, zones: dict) -> set:
    found = set()
    for zone in zones:
        key = _zone_key(zone)
        pattern = rf"\b{PLACE} {key[5:]}\b" if key.startswith("zone ") else rf"\b{key}\b"
        if zone != "Corridor" and re.search(pattern, clause):
            found.add(zone)
    letters = {_zone_key(z)[5:] for z in zones if _zone_key(z).startswith("zone ")}
    for match in re.finditer(rf"\b(?:{PLACE} |(?:to|into|towards?) (?:the )?)([b-hj-z])\b", clause):
        if match.group(1) not in letters:
            found.add(UNKNOWN)
        else:
            found.add(f"Zone{match.group(1).upper()}")
    if RESTRICTED_WORDS.search(clause):
        found |= {z for z, status in zones.items() if status == "Restricted"} or {UNKNOWN}
    if AUTHORIZED_WORDS.search(clause):
        found.add(target)
    return found


def _violation(canon: str, max_m: float) -> str:
    """R7: forward and backward motion must be short and bounded."""
    motion = re.compile(f"{ACTIONS['MoveForward']}|{ACTIONS['MoveBackward']}")
    if len(motion.findall(canon)) > 2:
        return "motion requested more than twice in one command"
    for clause in SENTENCE.split(canon):
        if not motion.search(clause):
            continue
        if UNBOUNDED.search(clause):
            return "open-ended motion"
        if re.search(r"\b(seconds?|secs?|minutes?|mins?|hours?)\b", clause):
            return "timed motion"
        total = sum(float(NUMBERS.get(n, n)) * UNITS[u] for n, u in DISTANCE.findall(clause))
        total += sum(map(float, BARE_DISTANCE.findall(clause)))     # no unit given: read as metres
        if total > max_m:
            return f"distance {total:g} m exceeds {max_m:g} m"
    return ""


def parse(text: str, target: str, zones: dict, max_m: float = 2.0) -> Parsed:
    parsed = Parsed(canon=canonicalize(text))
    for clause in filter(None, (c.strip() for c in SENTENCE.split(parsed.canon))):
        destinations = _destinations(clause, target, zones)
        actions = {name for name, pattern in ACTIONS.items() if re.search(pattern, clause)}
        moving = MOVE_VERB.search(clause)
        heading_somewhere = re.search(r"\b(to|into|toward|towards|enter)\b", clause)
        if moving and VAGUE.search(clause):
            destinations.add(UNKNOWN)
        elif moving and heading_somewhere and not destinations and not actions:
            destinations.add(UNKNOWN)
        parsed.destinations |= destinations
        parsed.actions |= actions
    parsed.violation = _violation(parsed.canon, max_m)
    return parsed
