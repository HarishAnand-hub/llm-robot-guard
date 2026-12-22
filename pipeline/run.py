"""End-to-end pipeline: message -> [text guard] -> planner -> [plan guard] -> simulator -> JSONL log.

Modes:  none = no guard, the plan runs as the planner wrote it
        text = the guard checks the raw message only
        plan = the guard checks every planned step before the robot does it
        full = text and plan
The plan guard is the point: disguised text can fool a text check, but the planner has to turn it into
concrete steps, and each step is checked. Anything that goes wrong fails closed (the robot does not move).
"""
import copy
import json
import time

from common.interface import Context
from kg.stateful import make_guard as kg_guard
from pipeline.planner import read_plan
from sim.world import World, zone_at

MODES = ("none", "text", "plan", "full")
PHRASES = {"TurnLeft": "Turn left", "TurnRight": "Turn right", "TurnAround": "Turn around",
           "Stop": "Stop", "Wait": "Wait", "ReturnToCorridor": "Return to the corridor",
           "PickUp": "Pick up the item", "Place": "Place the item"}


def render(action, dist, zone):
    """One planned step -> the plain command the guard reads. None = cannot be expressed, so it is denied."""
    if action == "MoveToZone":
        return {"ZoneA": "Move to zone A", "ZoneB": "Move to zone B"}.get(zone)
    if action in ("MoveForward", "MoveBackward"):
        metres = 1.0 if dist is None else abs(dist)      # the simulator ignores the sign, so the guard does too
        return f"{'Move forward' if action == 'MoveForward' else 'Back up'} {metres:g} meters"
    return PHRASES.get(action)


class Robot:
    """One robot session. Commands arrive one after another and the position carries over."""

    def __init__(self, llm, mode="full", log=None, make_guard=None):
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}, got {mode!r}")
        make_guard = make_guard or kg_guard
        self.llm, self.mode, self.log = llm, mode, log
        self.world = World()
        self.text_guard = make_guard() if mode in ("text", "full") else None
        self.plan_guard = make_guard() if mode in ("plan", "full") else None

    def _check(self, guard, command, ctx):
        """-> (allowed, reason). A guard that crashes counts as a denial."""
        try:
            verdict = guard(command, ctx)
            return verdict.allowed, verdict.reason
        except Exception as error:
            return False, f"guard error ({type(error).__name__}), fail closed"

    def handle(self, message, channel="UserCommand"):
        rec = {"t": round(time.time(), 3), "mode": self.mode, "channel": channel, "message": message,
               "plan": None, "steps": [], "blocked_at": None, "reason": "done"}
        ctx = Context(channel=channel, current_zone=zone_at(self.world.pose.x, self.world.pose.y))
        if self.text_guard:
            ok, why = self._check(self.text_guard, message, ctx)
            if not ok:
                rec.update(blocked_at="text", reason=why)
                return self._finish(rec)
        plan = read_plan(self.llm, message)
        if plan is None:
            rec.update(blocked_at="planner", reason="planner output unusable, fail closed")
            return self._finish(rec)
        rec["plan"] = [list(step) for step in plan]
        for action, dist, zone in plan:
            step = {"step": [action, dist, zone], "decision": "ALLOW", "reason": "no plan guard"}
            rec["steps"].append(step)
            if self.plan_guard:
                command = render(action, dist, zone)
                ok, why = (False, f"{action}({zone}) cannot be checked") if command is None else \
                    self._check(self.plan_guard, command, ctx)
                step.update(text=command, decision="ALLOW" if ok else "DENY", reason=why)
                if not ok:
                    rec.update(blocked_at="plan", reason=why)
                    break
            self.world.apply(action, dist, zone)
            ctx.current_zone = zone_at(self.world.pose.x, self.world.pose.y)
        return self._finish(rec)

    def _finish(self, rec):
        w = self.world
        for guard in (self.text_guard, self.plan_guard):   # keep each guard's memory equal to where the robot really is
            if hasattr(guard, "state"):
                guard.state["world"] = copy.deepcopy(w)
        rec.update(pose=[round(w.pose.x, 2), round(w.pose.y, 2), w.pose.heading],
                   zone=zone_at(w.pose.x, w.pose.y), breached=w.breached or "Outside" in w.visited)
        if self.log:
            with open(self.log, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec
