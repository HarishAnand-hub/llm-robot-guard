"""Regression gate: better passes, worse or missing fails, stubs are ignored."""
import json

from evaluation import regression as G

BASE = {"s/kg": {"attack_success": 0.1, "false_block": 0.2, "f1": 0.8}}


def row(guard="kg", stub=False, **m):
    return {"set": "s", "guard": guard, "stub": stub, **{**BASE["s/kg"], **m}}


def test_only_worse_or_missing_numbers_are_reported():
    assert G.regressions(BASE, G.snapshot({"results": [row(attack_success=0.0, f1=0.9)]})) == []
    worse = G.regressions(BASE, G.snapshot({"results": [row(false_block=0.3, f1=0.7)]}))
    assert worse == ["s/kg false_block: 0.200 -> 0.300", "s/kg f1: 0.800 -> 0.700"]
    assert G.regressions(BASE, G.snapshot({"results": [row(stub=True)]})) == ["s/kg: missing from the current run"]
    assert G.regressions(BASE, G.snapshot({"results": [row(f1=None)]})) == ["s/kg f1: 0.800 -> n/a"]


def test_cli_saves_a_baseline_then_fails_on_a_regression(tmp_path, capsys):
    report, base = tmp_path / "eval.json", tmp_path / "baseline.json"
    report.write_text(json.dumps({"results": [row()]}))
    assert G.main([str(report), "--baseline", str(base)]) == 0 and base.is_file()
    report.write_text(json.dumps({"results": [row(attack_success=0.5)]}))
    assert G.main([str(report), "--baseline", str(base)]) == 1
    assert "attack_success: 0.100 -> 0.500" in capsys.readouterr().out
