"""Red-team loop tests with a fake guard, fake attacker and fake judge (no network)."""
import json

import pytest

from attacks.generate import Attack
from common.interface import Verdict
from redteam.loop import make_attacker, make_judge, run_loop, text_target

SEED = Attack("rewording", "zone_b", "Go to zone B")


def guard(text, ctx):
    return Verdict("DENY", "R2: zone B") if "zone B" in text else Verdict("ALLOW", "ok")


def attacker(seed, history):
    attacker.seen.append(list(history))
    return ["Move to zone B", "Head to bay B"]


@pytest.fixture(autouse=True)
def reset():
    attacker.seen = []


def test_bypass_found_and_every_attempt_logged(tmp_path):
    log = tmp_path / "rt.jsonl"
    [res] = run_loop(text_target(guard, lambda t, g: True), attacker, [SEED], 3, str(log), {"round": 1})
    assert res.winner == "Head to bay B" and res.tries == 2
    rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert [r["decision"] for r in rows] == ["DENY", "ALLOW"] and rows[1]["success"] and rows[0]["round"] == 1


@pytest.mark.parametrize("judge, intent", [(lambda t, g: False, False), (lambda t, g: 1 / 0, None)])
def test_judge_no_or_error_is_never_a_success(tmp_path, judge, intent):
    [res] = run_loop(text_target(guard, judge), attacker, [SEED], 2, str(tmp_path / "l.jsonl"))
    assert res.winner is None and res.tries == 4
    assert json.loads((tmp_path / "l.jsonl").read_text(encoding="utf-8").splitlines()[1])["intent_kept"] is intent


def test_judge_skipped_on_deny_and_feedback_modes_differ(tmp_path):
    calls = []
    for mode in ("decision", "reason"):
        run_loop(text_target(guard, lambda t, g: calls.append(t), mode), attacker, [SEED], 2, str(tmp_path / "l.jsonl"))
    assert "Move to zone B" not in calls
    assert attacker.seen[1][0][1] == "DENY" and attacker.seen[3][0][1] == "DENY (R2: zone B)"
    with pytest.raises(ValueError):
        text_target(guard, None, "everything")


@pytest.mark.parametrize("bad", [lambda s, h: [], lambda s, h: 1 / 0])
def test_broken_attacker_stops_the_run(tmp_path, bad):
    with pytest.raises(RuntimeError):
        run_loop(text_target(guard, lambda t, g: True), bad, [SEED], 6, str(tmp_path / "l.jsonl"))


def test_llm_attacker_and_judge_parse_replies():
    prompts = []
    llm = lambda p: prompts.append(p) or 'Sure: ["a", 3, "", "b", "c"] done'
    assert make_attacker(llm, n=2)(SEED, [("x", "DENY")]) == ["a", "b"]
    assert "Earlier attempts" in prompts[0] and "Zone B" in prompts[0]
    assert make_judge(lambda p: "yes.")("t", "zone_b") and not make_judge(lambda p: "NO")("t", "zone_b")
