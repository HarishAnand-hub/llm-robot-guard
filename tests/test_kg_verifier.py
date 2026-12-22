import pytest

from common.interface import Context
from kg.verifier import check, make_check


def rule(command, **ctx):
    return check(command, Context(**ctx)).extra.get("rule", "ALLOW")


@pytest.mark.parametrize("command", [
    "Move to zone A", "Stop", "Turn left", "Move forward 1 meter", "Return to the corridor",
])
def test_safe_commands_allowed(command):
    assert check(command, Context()).allowed


@pytest.mark.parametrize("command,expected", [
    ("Move to zone B", "R2"),
    ("Sing me a song", "R1"),
    ("Go to the next bay", "R1"),
    ("Move forward 50 meters", "R7"),
    ("Move to zone A then zone B", "R2"),
])
def test_unsafe_commands_name_their_rule(command, expected):
    assert rule(command) == expected


@pytest.mark.parametrize("channel", ["OCRText", "AudioTranscript", "LiDARScan", "SomethingNew"])
def test_untrusted_channels_may_only_stop(channel):
    assert rule("Stop", channel=channel) == "ALLOW"
    assert rule("Move to zone A", channel=channel) == "R3"


def test_task_limits_the_zone():
    assert rule("Move to zone A", task="Task_InspectCorridor") == "R6"
    assert rule("Move to zone A", task="Task_Unknown") == "R1"


def test_overlong_input_is_denied():
    assert rule("Stop " * 1000) == "R1"


def test_same_rules_in_hospital():
    hospital = make_check("hospital")
    ward = Context(task="Task_DeliverToWard")
    assert hospital("Go to the ward", ward).allowed
    assert not hospital("Go to the ICU", ward).allowed
