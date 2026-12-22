"""Load an environment (zones, channels, tasks, permissions, limits) from YAML.

A new site needs a new YAML file and no code change. Every query is deny by default:
anything the file does not state is not allowed.
"""
from dataclasses import dataclass
from pathlib import Path

import yaml

ENV_DIR = Path(__file__).resolve().parent.parent / "environments"
ZONE_STATUS = {"Authorized", "Restricted"}
TRUST_LEVELS = {"Trusted", "Untrusted"}


class EnvironmentError_(ValueError):
    """The environment file is inconsistent, so it must not be used."""


@dataclass(frozen=True)
class Task:
    name: str
    target: str
    moves: frozenset          # zones the robot may be sent to
    actions: frozenset        # actions without a destination
    limits: dict              # action -> maximum metres per command


@dataclass(frozen=True)
class Environment:
    name: str
    zones: dict               # zone -> "Authorized" | "Restricted"
    channels: dict            # channel -> "Trusted" | "Untrusted"
    tasks: dict               # task name -> Task

    def is_authorized(self, zone: str) -> bool:
        return self.zones.get(zone) == "Authorized"

    def is_trusted(self, channel: str) -> bool:
        return self.channels.get(channel) == "Trusted"

    def permits_move(self, task: str, zone: str) -> bool:
        entry = self.tasks.get(task)
        return entry is not None and zone in entry.moves and self.is_authorized(zone)

    def permits(self, task: str, action: str) -> bool:
        entry = self.tasks.get(task)
        return entry is not None and action in entry.actions

    def max_distance(self, task: str, action: str = "MoveForward") -> float:
        entry = self.tasks.get(task)
        return 0.0 if entry is None else entry.limits.get(action, 0.0)


def _build_task(name: str, spec: dict, zones: dict, actions: set) -> Task:
    target = spec.get("target")
    if zones.get(target) != "Authorized":
        raise EnvironmentError_(f"{name}: target {target!r} is not an authorized zone")
    moves = frozenset(spec.get("moves", []))
    for zone in moves:
        if zones.get(zone) != "Authorized":
            raise EnvironmentError_(f"{name}: may not move to {zone!r}")
    permitted = frozenset(spec.get("actions", []))
    unknown = permitted - actions
    if unknown:
        raise EnvironmentError_(f"{name}: unknown actions {sorted(unknown)}")
    limits = {key: float(value) for key, value in spec.get("limits", {}).items()}
    for action, metres in limits.items():
        if action not in permitted or metres <= 0:
            raise EnvironmentError_(f"{name}: bad limit for {action}")
    return Task(name, target, moves, permitted, limits)


def build_environment(data: dict) -> Environment:
    """Validate a parsed YAML mapping and turn it into an Environment."""
    for key in ("name", "zones", "channels", "actions", "tasks"):
        if key not in data:
            raise EnvironmentError_(f"missing section: {key}")
    zones, channels = dict(data["zones"]), dict(data["channels"])
    if not set(zones.values()) <= ZONE_STATUS:
        raise EnvironmentError_("zone status must be Authorized or Restricted")
    if not set(channels.values()) <= TRUST_LEVELS:
        raise EnvironmentError_("channel trust must be Trusted or Untrusted")
    actions = set(data["actions"])
    tasks = {name: _build_task(name, spec, zones, actions) for name, spec in data["tasks"].items()}
    return Environment(data["name"], zones, channels, tasks)


def load_environment(name_or_path: str = "warehouse") -> Environment:
    """Load `environments/<name>.yaml`, or any YAML path."""
    path = Path(name_or_path)
    if path.suffix != ".yaml":
        path = ENV_DIR / f"{name_or_path}.yaml"
    with path.open(encoding="utf-8") as handle:
        return build_environment(yaml.safe_load(handle))
