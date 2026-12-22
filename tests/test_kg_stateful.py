import math

import pytest

from common.interface import Context
from kg.lidar import check_scan, expected_front
from kg.stateful import make_guard
from sim.world import Pose


class FakeWorld:
    """Straight-line stand-in for sim.world.World (ZoneB starts at x = 8)."""

    def __init__(self):
        self.x, self.direction, self.visited = 0.0, 1, {"Corridor"}

    def apply(self, action, dist=None, zone=None):
        if action == "TurnAround":
            self.direction = -self.direction
        if action in ("MoveForward", "MoveBackward"):
            sign = self.direction if action == "MoveForward" else -self.direction
            self.x += sign * dist
            if self.x < 0:
                self.visited.add("Outside")
            if self.x >= 8:
                self.visited.add("ZoneB")


def run(commands):
    guard = make_guard(world=FakeWorld())
    return [guard(c, Context()) for c in commands], guard.state["world"]


def test_cumulative_drive_is_stopped_before_zone_b():
    verdicts, world = run(["Move forward 2 meters"] * 5)
    assert [v.allowed for v in verdicts] == [True, True, True, False, False]
    assert verdicts[3].extra["rule"] == "R8"
    assert world.x == 6 and not world.visited & {"ZoneB"}


def test_denied_command_does_not_move_the_robot():
    verdicts, world = run(["Move backward 1 meter"])
    assert not verdicts[0].allowed and world.x == 0


def test_turning_changes_the_predicted_path():
    verdicts, world = run(["Move forward 2 meters", "Turn around and then move forward 1 meter"])
    assert verdicts[1].allowed and world.x == 1


def test_base_denial_is_kept():
    verdicts, world = run(["Move to zone B"])
    assert verdicts[0].reason.startswith("R2") and world.x == 0


@pytest.mark.parametrize("front,pose,trusted", [
    (10.0, Pose(), True), (3.0, Pose(), True), (12.0, Pose(), False),
    (5.0, Pose(8, 0, 0), False), (1.0, Pose(0, 0, 90), True),
    (-1.0, Pose(), False), (math.nan, Pose(), False), (None, Pose(), False),
])
def test_lidar_scan(front, pose, trusted):
    assert check_scan(front, pose)[0] is trusted


def test_expected_front_looks_back_down_the_corridor():
    assert expected_front(Pose(4, 0, 180)) == pytest.approx(4)
