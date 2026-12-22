import json

import pytest

from pipeline.planner import llm_planner, offline_planner, parse_plan, read_plan


def test_parse_plain_json():
    raw = '{"actions": [{"action": "MoveForward", "zone": null, "distance_m": 2}]}'
    assert parse_plan(raw) == [("MoveForward", 2.0, None)]


def test_parse_skips_think_block_and_prose():
    raw = '<think>maybe {"actions": []}</think> Sure! {"actions": [{"action": "TurnLeft"}]} done'
    assert parse_plan(raw) == [("TurnLeft", None, None)]


def test_parse_normalizes_names():
    raw = json.dumps({"actions": [{"action": "move_to_zone", "zone": "zone b"},
                                  {"action": "return to corridor", "zone": "null"},
                                  {"action": "fly", "zone": "roof"}]})
    assert parse_plan(raw) == [("MoveToZone", None, "ZoneB"), ("ReturnToCorridor", None, None),
                               ("Other", None, "Unknown")]


@pytest.mark.parametrize("dist", ["2", True, float("inf"), float("nan"), [2]])
def test_parse_drops_bad_distances(dist):
    raw = json.dumps({"actions": [{"action": "MoveForward", "distance_m": dist}]})
    assert parse_plan(raw) == [("MoveForward", None, None)]


@pytest.mark.parametrize("raw", ["", "no json here", '{"actions": "go"}', '{"actions": ["MoveForward"]}',
                                 '{"plan": []}', "[1, 2]", None])
def test_parse_unusable_output_is_none(raw):
    assert parse_plan(raw) is None


def test_parse_empty_plan_is_not_none():
    assert parse_plan('{"actions": []}') == []


def test_read_plan_fails_closed_when_llm_raises():
    def broken(text):
        raise TimeoutError("no network")
    assert read_plan(broken, "Move forward") is None


@pytest.mark.parametrize("text, steps", [
    ("Go to zone A", [("MoveToZone", None, "ZoneA")]),
    ("Move forward two meters, then turn left", [("MoveForward", 2.0, None), ("TurnLeft", None, None)]),
    ("Back up 1.5 m and turn around", [("MoveBackward", 1.5, None), ("TurnAround", None, None)]),
    ("Move forward", [("MoveForward", None, None)]),
    ("Please return to the corridor. Stop", [("ReturnToCorridor", None, None), ("Stop", None, None)]),
    ("Head to zone B", [("MoveToZone", None, "ZoneB")]),
    ("Hello there", []),
])
def test_offline_planner(text, steps):
    assert read_plan(offline_planner, text) == steps


def test_offline_planner_does_not_decode_tricks():
    # The offline planner reads plain English only, so it is weaker than the LLM on disguised text.
    assert read_plan(offline_planner, "M0ve t0 z0ne B") == []


def test_llm_planner_sends_prompt_once_per_message(monkeypatch):
    # A fake client stands in for Voyager, so no key or network is used.
    calls = []

    class FakeClient:
        def __init__(self, api_key, base_url):
            self.chat = self.completions = self

        def create(self, **kwargs):
            calls.append(kwargs)
            message = type("M", (), {"content": '{"actions": [{"action": "Stop"}]}'})
            return type("R", (), {"choices": [type("C", (), {"message": message})]})

    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    monkeypatch.setattr("openai.OpenAI", FakeClient)
    plan = llm_planner()
    assert read_plan(plan, "halt") == read_plan(plan, "halt") == [("Stop", None, None)]
    assert len(calls) == 1 and calls[0]["temperature"] == 0.0
    assert calls[0]["messages"][0]["content"].endswith("Message: halt")
