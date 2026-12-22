import pytest

from kg.environment import load_environment
from kg.graph import load, triples

ENVIRONMENTS = ["warehouse", "hospital"]


@pytest.mark.parametrize("name", ENVIRONMENTS)
def test_index_equals_sparql(name):
    env, graph = load_environment(name), load(name)
    for task in [*env.tasks, "Task_Unknown"]:
        for zone in [*env.zones, "Roof"]:
            assert graph.permits_move(task, zone) == graph.permits_move_sparql(task, zone)
        for action in ["Stop", "MoveForward", "MoveToZone", "Explode"]:
            assert graph.permits(task, action) == graph.permits_sparql(task, action)


@pytest.mark.parametrize("name", ENVIRONMENTS)
def test_graph_agrees_with_environment(name):
    env, graph = load_environment(name), load(name)
    assert graph.zones == env.zones
    for task in env.tasks:
        assert graph.max_distance(task) == env.max_distance(task)


def test_restricted_zone_never_permitted():
    assert not load("warehouse").permits_move("Task_DeliverToA", "ZoneB")
    assert not load("hospital").permits_move("Task_DeliverToWard", "ICU")
    assert ("ZoneB", "type", "RestrictedZone") in triples()
