"""The names other modules depend on (see CONTRACT.md)."""
from common.interface import Context, Verdict
from kg import graph
from kg.stateful import make_guard


class StillWorld:
    """World that never enters a forbidden region."""

    def __init__(self):
        self.visited, self.applied = {"Corridor"}, []

    def apply(self, action, dist=None, zone=None):
        self.applied.append((action, dist, zone))


def test_triples_are_plain_strings():
    edges = graph.triples()
    assert edges and all(len(edge) == 3 for edge in edges)
    assert all(isinstance(part, str) for edge in edges for part in edge)


def test_guard_accepts_a_custom_base():
    def deny_all(command, ctx):
        return Verdict("DENY", "custom")

    world = StillWorld()
    guard = make_guard(base=deny_all, world=world)
    assert guard("Stop", Context()).reason == "custom"
    assert guard.state["world"].applied == []


def test_allowed_command_is_committed_to_the_world():
    guard = make_guard(world=StillWorld())
    assert guard("Turn right", Context()).allowed
    assert guard.state["world"].applied == [("TurnRight", None, None)]


def test_two_guards_do_not_share_position():
    first, second = make_guard(world=StillWorld()), make_guard(world=StillWorld())
    first("Turn left", Context())
    assert second.state["world"].applied == []


def test_graph_load_is_cached():
    assert graph.load("warehouse") is graph.load("warehouse")
