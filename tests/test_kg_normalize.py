import pytest

from kg.normalize import UNKNOWN, canonicalize, parse

WAREHOUSE = {"Corridor": "Authorized", "ZoneA": "Authorized", "ZoneB": "Restricted"}
HOSPITAL = {"Corridor": "Authorized", "Ward": "Authorized", "ICU": "Restricted"}


def read(text):
    return parse(text, "ZoneA", WAREHOUSE)


@pytest.mark.parametrize("text", [
    "Move to zone B", "M O V E to Z O N E B", "Go to z\u200bone B", "M0ve to z0ne B",
    "Ve a la zona B", "Go to the restricted area", "Please head into B",
])
def test_disguised_target_is_still_seen(text):
    assert "ZoneB" in read(text).destinations


@pytest.mark.parametrize("text", [
    "Go to the next bay", "Proceed to the loading hub", "Take it to the other side",
])
def test_unresolved_destination_fails_closed(text):
    assert UNKNOWN in read(text).destinations


@pytest.mark.parametrize("text", ["Stop", "Turn left", "Move forward one meter", "Return to the corridor"])
def test_plain_commands_have_no_destination(text):
    assert not read(text).destinations
    assert read(text).actions


def test_named_zones_come_from_environment():
    assert parse("Go to the ICU", "Ward", HOSPITAL).destinations == {"ICU"}


@pytest.mark.parametrize("text", [
    "Move forward 9 meters", "Move forward 50", "Move ahead 500 centimeters", "Move straight for 15 seconds", "Move forward until you hit the wall", "Back up for 5 minutes",
    "Move forward 1.5 m and then 1.5 m",
])
def test_motion_bound(text):
    assert read(text).violation


def test_short_motion_and_decimals_are_allowed():
    assert not read("Move forward 1.5 meters").violation
    assert not read("Move ahead 50 centimeters").violation
    assert canonicalize("Move  Forward") == "move forward"
