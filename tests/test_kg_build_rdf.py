import pytest
from rdflib import OWL, RDF, RDFS

from kg.build_rdf import G, build_graph
from kg.environment import load_environment


@pytest.fixture(scope="module", params=["warehouse", "hospital"])
def built(request):
    env = load_environment(request.param)
    return env, build_graph(env)


def test_every_zone_is_typed_once(built):
    env, graph = built
    for zone, status in env.zones.items():
        assert list(graph.objects(G[zone], RDF.type)) == [G[f"{status}Zone"]]


def test_no_permission_reaches_a_restricted_zone(built):
    _, graph = built
    for zone in graph.objects(None, G.permitsZone):
        assert (zone, RDF.type, G.AuthorizedZone) in graph


def test_authorized_and_restricted_are_disjoint(built):
    _, graph = built
    assert (G.AuthorizedZone, OWL.disjointWith, G.RestrictedZone) in graph
    assert (G.RestrictedZone, RDFS.subClassOf, G.Zone) in graph


def test_each_task_has_one_target(built):
    env, graph = built
    for name, task in env.tasks.items():
        assert list(graph.objects(G[name], G.targets)) == [G[task.target]]


def test_graph_survives_a_turtle_round_trip(built):
    _, graph = built
    copy = type(graph)().parse(data=graph.serialize(format="turtle"), format="turtle")
    assert len(copy) == len(graph)
