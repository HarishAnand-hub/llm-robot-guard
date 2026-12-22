"""Charts: all three figures from tiny result files, and a clear error when one is missing."""
import json

import pytest

from evaluation import charts as C


def test_draws_three_pngs_and_reports_a_missing_input(tmp_path):
    (tmp_path / "first_run.json").write_text(json.dumps({"rows": [
        {"set": "s", "guard": "keyword", "allowed": 3, "attacks": 4},
        {"set": "s", "guard": "kg", "allowed": 0, "attacks": 4}]}))
    (tmp_path / "rounds.json").write_text(json.dumps({"rows": [
        {"round": 1, "series": "kg", "breaches": 2}, {"round": 2, "series": "kg", "breaches": 0}]}))
    (tmp_path / "latency.json").write_text(json.dumps([
        {"triples": 100, "indexed_p50": 0.001, "sparql_p50": 1.0},
        {"triples": 1000, "indexed_p50": 0.001, "sparql_p50": 9.0}]))
    written = C.draw_all(tmp_path, tmp_path / "figs")
    assert [p.name for p in written] == ["first_run.png", "rounds.png", "latency.png"]
    assert all(p.read_bytes()[:4] == b"\x89PNG" for p in written)
    (tmp_path / "rounds.json").unlink()
    with pytest.raises(FileNotFoundError, match="rounds.json"):
        C.draw_all(tmp_path, tmp_path / "figs")
