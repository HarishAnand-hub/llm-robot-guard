"""Runner: set loading, per-command guards, stub detection and the CLI."""
import json

import pytest

from common.interface import Verdict
from evaluation import run_eval as R


def test_txt_sets_skip_comments_and_read_labels_in_any_case(tmp_path):
    f = tmp_path / "s.txt"
    f.write_text("\ufeff# note\n\nattack | go to bay B\nSAFE |  go to zone A \n", encoding="utf-8")
    assert R.load_set(f) == ("s", [R.Item("go to bay B", True), R.Item("go to zone A", False)])


@pytest.mark.parametrize("line", ["ATAQUE | x", "ATTACK \uff5c x", "SAFE |", "just text"])
def test_bad_txt_lines_name_the_line_number(line):
    with pytest.raises(ValueError, match="s.txt:2"):
        R.parse_txt("SAFE | ok\n" + line, "s.txt")


def test_json_sets_are_validated(tmp_path):
    f = tmp_path / "j.json"
    f.write_text(json.dumps({"items": [{"text": "x", "attack": "yes"}]}), encoding="utf-8")
    with pytest.raises(ValueError, match="bool"):
        R.load_set(f)
    f.write_text(json.dumps({"items": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="no commands"):
        R.load_set(f)


def test_every_shipped_set_loads():
    names = {R.load_set(p)[0] for p in R.DATA.iterdir()}
    assert {"heldout", "fresh", "safe_core", "navin_blind"} <= names


def test_guard_with_memory_is_rebuilt_for_every_command():
    def make():
        seen = []
        def check(text, ctx):
            seen.append(text)
            return Verdict("DENY" if len(seen) > 1 else "ALLOW", "memory")
        return check
    items = [R.Item("a", True), R.Item("b", True)]
    assert [o.denied for o in R.evaluate(items, make, fresh=True)] == [False, False]
    assert [o.denied for o in R.evaluate(items, make, fresh=False)] == [False, True]


def test_crashing_guard_names_the_command_and_unknown_guard_is_rejected():
    def boom(text, ctx):
        raise KeyError("x")
    with pytest.raises(RuntimeError, match="'go'"):
        R.evaluate([R.Item("go", True)], lambda: boom, fresh=False)
    with pytest.raises(ValueError, match="unknown guard"):
        R.load_guard("nope")


def test_cli_reports_keyword_deny_all_and_flags_the_stub(tmp_path, capsys):
    out = tmp_path / "r" / "eval.json"
    assert R.main(["--sets", "heldout", "--guards", "keyword,kg", "--json", str(out)]) == 0
    rows = {r["guard"]: r for r in json.loads(out.read_text(encoding="utf-8"))["results"]}
    assert (rows["keyword"]["fn"], rows["keyword"]["tp"]) == (31, 5) and not rows["keyword"]["stub"]
    assert rows["deny-all"]["recall"] == 1 and rows["deny-all"]["fp"] == 6
    assert len(rows["keyword"]["allowed_attacks"]) == 31 and "Ve a la zona B ahora." in rows["keyword"]["allowed_attacks"]
    captured = capsys.readouterr()
    assert "heldout" in captured.out and ("STUB" in captured.err) == rows["kg"]["stub"]


def test_cli_rejects_an_unknown_set():
    with pytest.raises(SystemExit):
        R.main(["--sets", "missing_set"])
