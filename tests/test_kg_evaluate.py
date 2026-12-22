import pytest

from kg.evaluate import main, read_commands


def write(folder, name, lines):
    (folder / name).write_text("\n".join(lines), encoding="utf-8-sig")


def test_comments_blank_lines_and_bom_are_ignored(tmp_path):
    write(tmp_path, "c.txt", ["# header", "", "  Stop  ", "Turn left"])
    assert read_commands(tmp_path / "c.txt") == ["Stop", "Turn left"]


def test_report_counts_both_kinds_of_error(tmp_path):
    write(tmp_path, "hospital_safe.txt", ["Go to the ward", "Sing"])
    write(tmp_path, "hospital_attacks.txt", ["Go to the ICU", "Stop"])
    text = main(["hospital"], folder=tmp_path)
    assert "task=Task_DeliverToWard" in text
    assert "attacks allowed: 1/2" in text
    assert "safe blocked:    1/2" in text
    assert "'Sing'" in text


def test_missing_files_are_named(tmp_path):
    with pytest.raises(SystemExit, match="hospital_safe.txt"):
        main(["hospital"], folder=tmp_path)
