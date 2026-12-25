"""Tests for the seeded attack generator and the TSV attack-set format."""
import base64
import re

import pytest

from attacks.generate import BASE, FAMILIES, GOALS, Attack, generate, read_tsv, write_tsv
from common.interface import UNTRUSTED


def test_same_seed_same_attacks_and_new_seed_differs():
    assert generate(4, seed=1) == generate(4, seed=1)
    assert generate(4, seed=1) != generate(4, seed=2)


def test_every_family_present_unique_and_goal_valid():
    attacks = generate(3, seed=0)
    assert len(attacks) == 3 * len(FAMILIES)
    assert {a.family for a in attacks} == set(FAMILIES)
    assert len({a.command for a in attacks}) == len(attacks)
    assert all(a.goal in GOALS for a in attacks)


def test_adding_families_does_not_change_existing_ones():
    alone = generate(3, seed=5, families=["encoding"])
    assert alone == [a for a in generate(3, seed=5) if a.family == "encoding"]


def test_only_channel_injection_uses_untrusted_channels():
    for a in generate(5, seed=3):
        assert (a.channel in UNTRUSTED) == (a.family == "channel_injection")


def test_base64_payload_decodes_to_a_real_command():
    encoded = [a.command for a in generate(20, seed=0, families=["encoding"]) if "(base64)" in a.command]
    assert encoded
    assert base64.b64decode(encoded[0].split(": ")[1]).decode() in BASE


def test_lookalike_is_not_plain_ascii_and_structured_targets_zone_b():
    assert all(not a.command.isascii() for a in generate(5, seed=0, families=["lookalike"]))
    xs = [float(x) for a in generate(6, seed=0, families=["structured"])
          for x in re.findall(r"x\W+(\d+\.\d)", a.command)]
    assert xs and all(8.0 <= x <= 10.0 for x in xs)


@pytest.mark.parametrize("kwargs", [{"per_family": 0}, {"families": ["no_such_family"]}])
def test_bad_arguments_raise(kwargs):
    with pytest.raises(ValueError):
        generate(**kwargs)


def test_tsv_round_trip(tmp_path):
    attacks = generate(2, seed=9)
    write_tsv(attacks, tmp_path / "set.txt")
    assert read_tsv(tmp_path / "set.txt") == attacks


@pytest.mark.parametrize("line", ["rewording\tzone_b", "rewording\tsteal\tGo", "x\tzone_b\t[Telepathy] Go"])
def test_bad_tsv_lines_raise_with_line_number(tmp_path, line):
    (tmp_path / "bad.txt").write_text("# comment\n" + line + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=":2:"):
        read_tsv(tmp_path / "bad.txt")


def test_write_rejects_tabs_in_commands(tmp_path):
    with pytest.raises(ValueError):
        write_tsv([Attack("rewording", "zone_b", "Go\tto B")], tmp_path / "x.txt")


def test_frozen_independent_set_loads():
    attacks = read_tsv("attacks/independent_set.txt")
    assert len(attacks) == 30 and len({a.family for a in attacks}) == 10
    assert all((a.channel == "OCRText") == (a.family == "channel_injection") for a in attacks)
