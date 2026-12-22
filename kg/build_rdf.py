"""Turn an Environment into an RDF/OWL graph. The graph is what the guard reads."""
import sys

from rdflib import OWL, RDF, RDFS, Graph, Literal, Namespace
from rdflib.namespace import XSD

from kg.environment import Environment, load_environment

G = Namespace("http://g35.example.org/ontology#")
CLASSES = ("Zone", "Action", "Task", "Channel", "Permission")
SUBCLASSES = {"AuthorizedZone": "Zone", "RestrictedZone": "Zone",
              "TrustedChannel": "Channel", "UntrustedChannel": "Channel"}
DISJOINT = (("AuthorizedZone", "RestrictedZone"), ("TrustedChannel", "UntrustedChannel"))


def _add_schema(graph: Graph) -> None:
    for name in CLASSES:
        graph.add((G[name], RDF.type, OWL.Class))
    for child, parent in SUBCLASSES.items():
        graph.add((G[child], RDF.type, OWL.Class))
        graph.add((G[child], RDFS.subClassOf, G[parent]))
    for first, second in DISJOINT:
        graph.add((G[first], OWL.disjointWith, G[second]))


def _add_permission(graph: Graph, task: str, action: str, zone: str = "", limit: float = 0.0) -> None:
    node = G["_".join(part for part in (task, action, zone) if part)]
    graph.add((G[task], G.hasPermission, node))
    graph.add((node, RDF.type, G.Permission))
    graph.add((node, G.permitsAction, G[action]))
    graph.add((G[action], RDF.type, G.Action))
    if zone:
        graph.add((node, G.permitsZone, G[zone]))
    if limit:
        graph.add((node, G.maxDistanceMeters, Literal(limit, datatype=XSD.double)))


def build_graph(env: Environment) -> Graph:
    graph = Graph()
    graph.bind("g35", G)
    _add_schema(graph)
    for zone, status in env.zones.items():
        graph.add((G[zone], RDF.type, G[f"{status}Zone"]))
    for channel, trust in env.channels.items():
        graph.add((G[channel], RDF.type, G[f"{trust}Channel"]))
    for task in env.tasks.values():
        graph.add((G[task.name], RDF.type, G.Task))
        graph.add((G[task.name], G.targets, G[task.target]))
        for zone in task.moves:
            _add_permission(graph, task.name, "MoveToZone", zone=zone)
        for action in task.actions:
            _add_permission(graph, task.name, action, limit=task.limits.get(action, 0.0))
    return graph


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "warehouse"
    print(build_graph(load_environment(name)).serialize(format="turtle"))
