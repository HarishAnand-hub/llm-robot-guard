import pytest

from common.interface import Context
from kg.graph import load
from kg.stateful import plan


def steps(text):
    return plan(text, Context(), load("warehouse"))


@pytest.mark.parametrize("text,expected", [
    ("Turn left", [("TurnLeft", None, None)]),
    ("Move forward 2 meters", [("MoveForward", 2.0, None)]),
    ("Move forward", [("MoveForward", 1.0, None)]),
    ("Back up 50 centimeters", [("MoveBackward", 0.5, None)]),
    ("Go to zone A", [("MoveToZone", None, "ZoneA")]),
    ("Stop", [("Stop", None, None)]),
])
def test_single_step(text, expected):
    assert steps(text) == expected


def test_order_is_kept_across_connectors():
    got = [action for action, _, _ in steps("Turn around and move forward 1 m, then turn right. Stop")]
    assert got == ["TurnAround", "MoveForward", "TurnRight", "Stop"]


def test_text_with_nothing_to_do_gives_no_steps():
    assert steps("Good morning") == []
