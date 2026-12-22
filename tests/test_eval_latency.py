"""Latency benchmark with a fake graph loader (the real one is Harish's kg.graph.load)."""
import pytest

from evaluation import bench_latency as B


class FakeGraph:
    def __init__(self, disagree=False):
        self.disagree = disagree

    def permits_move(self, task, zone):
        return zone == "Zone0"

    def permits_move_sparql(self, task, zone):
        return (zone == "Zone0") != self.disagree

    def triples(self):
        return [("s", "p", "o")] * 7


def test_environment_is_consistent():
    env = B.environment(10)
    assert len(env["zones"]) == len(env["tasks"]) == 10
    for task in env["tasks"].values():
        assert all(env["zones"][z] == "Authorized" for z in task["moves"] + [task["target"]])
    with pytest.raises(ValueError):
        B.environment(1)


def test_rows_report_sizes_and_percentiles():
    rows = B.run([2, 4], reps=5, loader=lambda path: FakeGraph())
    assert [(r["zones"], r["triples"], r["reps"]) for r in rows] == [(2, 7, 5), (4, 7, 5)]
    assert all(0 <= r["indexed_p50"] <= r["indexed_p95"] for r in rows)


def test_disagreeing_answers_stop_the_run():
    with pytest.raises(RuntimeError, match="disagree"):
        B.run([2], reps=3, loader=lambda path: FakeGraph(disagree=True))
