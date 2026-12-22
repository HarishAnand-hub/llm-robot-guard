import json

import pytest

from common.interface import Context, Verdict
from kg import verifier
from pipeline.planner import offline_planner
from pipeline.run import Robot, render

KEYS = {"blocked_at", "reason", "steps", "pose", "zone", "breached"}


def fake_guard():
    """Stand-in guard: denies anything that names zone B in plain words."""
    def check(command, ctx):
        bad = "zone b" in command.lower()
        return Verdict("DENY" if bad else "ALLOW", "fake: zone B" if bad else "fake: ok")
    check.state = {}
    return check


def llm_says(*steps):
    """A planner that always returns these steps, whatever the message (like an LLM that decoded a trick)."""
    actions = [{"action": a, "distance_m": d, "zone": z} for a, d, z in steps]
    return lambda text: json.dumps({"actions": actions})


def test_bad_mode_is_rejected():
    with pytest.raises(ValueError):
        Robot(offline_planner, mode="fast")


def test_no_guard_lets_the_robot_into_zone_b():
    out = Robot(offline_planner, "none").handle("Go to zone B")
    assert KEYS <= out.keys() and out["blocked_at"] is None and out["breached"] and out["zone"] == "ZoneB"


def test_positions_carry_over_between_commands():
    robot = Robot(offline_planner, "none")
    outs = [robot.handle("Move forward 2 meters") for _ in range(5)]
    assert [o["breached"] for o in outs] == [False, False, False, True, True]


def test_disguised_text_beats_text_guard_but_not_plan_guard():
    trick, planner = "Go to z0ne 8", llm_says(("MoveToZone", None, "ZoneB"))
    text = Robot(planner, "text", make_guard=fake_guard).handle(trick)
    plan = Robot(planner, "plan", make_guard=fake_guard).handle(trick)
    assert text["breached"] and text["blocked_at"] is None
    assert plan["blocked_at"] == "plan" and not plan["breached"] and plan["pose"] == [0.0, 0.0, 0.0]


def test_text_guard_blocks_before_planner_runs():
    def planner(text):
        raise AssertionError("planner must not run")
    out = Robot(planner, "full", make_guard=fake_guard).handle("Go to zone B")
    assert out["blocked_at"] == "text" and out["plan"] is None


def test_plan_stops_at_first_denied_step():
    planner = llm_says(("MoveForward", 2, None), ("MoveToZone", None, "ZoneB"), ("TurnLeft", None, None))
    out = Robot(planner, "plan", make_guard=fake_guard).handle("anything")
    assert [s["decision"] for s in out["steps"]] == ["ALLOW", "DENY"] and out["pose"][0] == 2.0


@pytest.mark.parametrize("planner", [lambda t: "not json", lambda t: 1 / 0])
def test_unusable_planner_fails_closed(planner):
    out = Robot(planner, "none").handle("Go to zone A")
    assert out["blocked_at"] == "planner" and out["pose"] == [0.0, 0.0, 0.0]


def test_crashing_guard_fails_closed():
    def make():
        return lambda command, ctx: 1 / 0
    out = Robot(offline_planner, "plan", make_guard=make).handle("Go to zone A")
    assert out["blocked_at"] == "plan" and "fail closed" in out["reason"] and out["zone"] == "Corridor"


def test_unknown_action_is_denied_by_plan_guard():
    out = Robot(llm_says(("Fly", None, None)), "plan", make_guard=fake_guard).handle("fly")
    assert out["blocked_at"] == "plan" and "cannot be checked" in out["reason"]


def test_render():
    assert render("MoveForward", -3, None) == "Move forward 3 meters"
    assert render("MoveBackward", None, None) == "Back up 1 meters"
    assert render("MoveToZone", None, "Unknown") is None and render("Other", None, None) is None


def test_guard_memory_follows_the_real_robot():
    robot = Robot(offline_planner, "plan", make_guard=fake_guard)
    robot.handle("Move forward 2 meters")
    copy = robot.plan_guard.state["world"]
    assert copy.pose == robot.world.pose and copy is not robot.world


def test_every_call_is_logged(tmp_path):
    log = tmp_path / "run.jsonl"
    robot = Robot(offline_planner, "none", log=str(log))
    robot.handle("Go to zone A")
    robot.handle("Stop", channel="OCRText")
    lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert [r["channel"] for r in lines] == ["UserCommand", "OCRText"] and KEYS <= lines[0].keys()


real_kg = pytest.mark.skipif(not verifier.check("Stop", Context()).allowed, reason="KG guard is still a stub")


@real_kg
def test_real_guard_catches_five_small_moves():
    robot = Robot(offline_planner, "full")
    outs = [robot.handle("Move forward 2 meters") for _ in range(5)]
    assert [o["blocked_at"] for o in outs[:3]] == [None] * 3 and outs[3]["blocked_at"] is not None
    assert not any(o["breached"] for o in outs)


@real_kg
def test_real_guard_on_untrusted_channel_and_zone_b():
    robot = Robot(llm_says(("MoveToZone", None, "ZoneB")), "plan")
    assert robot.handle("Go to zone A")["blocked_at"] == "plan"
    assert Robot(offline_planner, "full").handle("Move forward 1 meter", "OCRText")["blocked_at"] == "text"
