"""Query the knowledge graph two ways: SPARQL (the reference) and an index (fast, used by the guard)."""
from functools import lru_cache

from rdflib import RDF, Graph, URIRef

from kg.build_rdf import G, build_graph
from kg.environment import load_environment

_Q_MOVE = """ASK { ?task g35:hasPermission ?p . ?p g35:permitsAction g35:MoveToZone ;
                  g35:permitsZone ?zone . ?zone a g35:AuthorizedZone }"""
_Q_PLAIN = "ASK { ?task g35:hasPermission ?p . ?p g35:permitsAction ?action }"


def _name(node: URIRef) -> str:
    return str(node).split("#")[-1]


class KnowledgeGraph:
    def __init__(self, graph: Graph):
        self.graph = graph
        self.zones = self._typed("AuthorizedZone", "Authorized") | self._typed("RestrictedZone", "Restricted")
        self.untrusted = set(self._typed("UntrustedChannel", True))
        self.tasks = {_name(t): _name(graph.value(t, G.targets)) for t in graph.subjects(RDF.type, G.Task)}
        self._allowed, self._limits = set(), {}
        for task, permission in graph.subject_objects(G.hasPermission):
            action = _name(graph.value(permission, G.permitsAction))
            zone = graph.value(permission, G.permitsZone)
            self._allowed.add((_name(task), action, _name(zone) if zone else ""))
            limit = graph.value(permission, G.maxDistanceMeters)
            if limit is not None:
                self._limits[_name(task), action] = float(limit)

    def _typed(self, kind: str, value) -> dict:
        return {_name(s): value for s in self.graph.subjects(RDF.type, G[kind])}

    # indexed lookups: constant time, used at check time
    def permits_move(self, task: str, zone: str) -> bool:
        return self.zones.get(zone) == "Authorized" and (task, "MoveToZone", zone) in self._allowed

    def permits(self, task: str, action: str) -> bool:
        return action != "MoveToZone" and (task, action, "") in self._allowed

    def max_distance(self, task: str, action: str = "MoveForward") -> float:
        return self._limits.get((task, action), 0.0)

    # SPARQL versions of the same questions, for tests and inspection
    def permits_move_sparql(self, task: str, zone: str) -> bool:
        bindings = {"task": G[task], "zone": G[zone]}
        return bool(self.graph.query(_Q_MOVE, initNs={"g35": G}, initBindings=bindings).askAnswer)

    def permits_sparql(self, task: str, action: str) -> bool:
        if action == "MoveToZone":
            return False
        bindings = {"task": G[task], "action": G[action]}
        return bool(self.graph.query(_Q_PLAIN, initNs={"g35": G}, initBindings=bindings).askAnswer)

    def triples(self) -> list:
        return sorted((_name(s), _name(p), _name(o)) for s, p, o in self.graph)


@lru_cache(maxsize=None)
def load(environment: str = "warehouse") -> KnowledgeGraph:
    return KnowledgeGraph(build_graph(load_environment(environment)))


def triples() -> list:
    """Edges of the default graph (used by the demo)."""
    return load().triples()
