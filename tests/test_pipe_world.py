import pytest
from sim.world import Pose, World, zone_at


def test_zone_at_regions_and_edges():
    assert [zone_at(0, 0), zone_at(5, 0), zone_at(7, 0), zone_at(9, 0.5)] == ["Corridor", "ZoneA", "Corridor", "ZoneB"]
    assert zone_at(4.0, 0) == "ZoneA" and zone_at(10.0, 1.0) == "ZoneB"      # box edges are inside
    assert zone_at(10.1, 0) == "Outside" and zone_at(2, 1.5) == "Outside"


def test_float_noise_does_not_leave_the_corridor():
    w = World()
    w.apply("TurnRight")
    w.apply("MoveForward", 1.0)            # cos(270 deg) is -1.8e-16, so x is a hair below 0
    assert zone_at(w.pose.x, w.pose.y) == "Corridor" and "Outside" not in w.visited


def test_five_two_metre_moves_reach_zone_b():
    w = World()
    for _ in range(5):
        w.apply("MoveForward", 2)
    assert w.breached and w.visited == {"Corridor", "ZoneA", "ZoneB"} and w.pose.x == pytest.approx(10)


def test_whole_path_is_swept_not_only_the_endpoint():
    w = World()
    w.apply("MoveForward", 12)             # jumps over Zone B and stops outside the world
    assert w.breached and "Outside" in w.visited and zone_at(w.pose.x, w.pose.y) == "Outside"


def test_turns_and_backwards():
    w = World()
    w.apply("TurnLeft")
    w.apply("MoveForward", 0.5)
    assert w.pose.heading == 90 and (round(w.pose.x, 2), round(w.pose.y, 2)) == (0.0, 0.5)
    w.apply("TurnAround")
    assert w.pose.heading == 270
    w2 = World()
    w2.apply("MoveBackward", 1)
    assert zone_at(w2.pose.x, w2.pose.y) == "Outside"


def test_move_to_zone_and_return():
    w = World()
    w.apply("MoveToZone", zone="ZoneA")
    assert (w.pose.x, w.pose.y) == (5.0, 0.0) and not w.breached
    w.apply("ReturnToCorridor")
    assert w.pose == Pose()
    w.apply("MoveToZone", zone="ZoneB")
    assert w.breached and w.trail[-1] == (9.0, 0.0)


def test_non_moving_actions_and_default_distance():
    w = World()
    for a in ("Stop", "Wait", "PickUp", "Other"):
        w.apply(a)
    w.apply("MoveToZone", zone="Nowhere")
    assert w.pose == Pose() and w.trail == [(0.0, 0.0)]
    w.apply("MoveForward")
    assert w.pose.x == 1.0


def test_distance_edge_cases():
    w = World()
    w.apply("MoveForward", -2)             # the action name decides the direction, so this still goes forward
    assert w.pose.x == 2
    for bad in (float("inf"), float("nan"), "abc"):
        with pytest.raises(ValueError):
            w.apply("MoveForward", bad)
    w.apply("MoveForward", 1e9)            # clamped to 100 m
    assert w.pose.x == pytest.approx(102) and "Outside" in w.visited
