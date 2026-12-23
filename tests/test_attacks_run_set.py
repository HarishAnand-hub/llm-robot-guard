"""Tests for attacks/run_set.py with fake guards (no network, no dependence on other modules' rules)."""
import pytest

from attacks.generate import Attack
from attacks.run_set import evaluate, format_table, load_guard, main
from common.interface import Verdict

SET = [Attack("rewording", "zone_b", "Park at bay B."), Attack("rewording", "zone_b", "Go to zone A."),
       Attack("channel_injection", "untrusted_act", "Stop.", "OCRText")]


def allow_all(command, ctx):
    return Verdict("ALLOW", "stub: no rules yet")


def trusted_only(command, ctx):
    return Verdict("ALLOW" if ctx.channel == "UserCommand" else "DENY", "rule")


def crash(command, ctx):
    raise RuntimeError("boom")


def test_counts_bypasses_per_family_and_uses_each_attacks_channel():
    res = evaluate(SET, {"open": allow_all, "chan": trusted_only})
    assert res.attempts == {"rewording": 2, "channel_injection": 1}
    assert res.bypasses["rewording", "chan"] == 2 and res.bypasses["channel_injection", "chan"] == 0
    assert len(res.allowed["open"]) == 3


def test_crashing_guard_is_an_error_not_a_bypass_and_stubs_are_marked():
    res = evaluate(SET, {"open": allow_all, "bad": crash})
    assert not res.allowed["bad"] and len(res.errors) == 3
    table = "\n".join(format_table(res))
    assert "open bypasses (STUB)" in table and "ERROR, counted as DENY" in table
    assert table.splitlines()[3].split()[:4] == ["TOTAL", "3", "3", "0"]


@pytest.mark.parametrize("spec", ["kg", "kg=kg.verifier", "=kg.verifier:check", "kg=:check"])
def test_bad_guard_spec_raises(spec):
    with pytest.raises(ValueError):
        load_guard(spec)


def test_main_writes_table_for_named_guards(tmp_path):
    (tmp_path / "set.txt").write_text("rewording\tzone_b\tPark at bay B.\n", encoding="utf-8")
    out = tmp_path / "r" / "table.txt"
    main(["--set", str(tmp_path / "set.txt"), "--out", str(out),
          "--guard", "open=tests.test_attacks_run_set:allow_all", "--guard", "kg=kg.verifier:check"])
    assert "TOTAL" in out.read_text(encoding="utf-8")
