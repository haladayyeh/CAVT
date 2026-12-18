# eval/test_measure_reading.py
"""From the repository root: python -m pytest eval/test_measure_reading.py"""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "measure_reading", Path(__file__).with_name("measure_reading.py"))
measure = importlib.util.module_from_spec(spec)
spec.loader.exec_module(measure)


def test_word_accuracy_ignores_spelling_variants_and_counts_repeats():
    assert measure.word_accuracy("إلى المكتبة", "الي المكتبه") == 100
    assert measure.word_accuracy("نعم نعم لا", "نعم لا") == pytest.approx(200 / 3)
    assert measure.word_accuracy("  ", "x") is None


@pytest.mark.parametrize("a, b, expected", [
    ("SharedFolders/HR", "HR", True), ("SharedFolders/HR/", "sharedfolders/hr", True),
    ("SharedFolders/IT", "HR", False), ("", "HR", False)])
def test_folders_are_compared_by_their_end(a, b, expected):
    assert measure.same_folder(a, b) is expected


def test_missing_answers_are_reported_as_not_checked(tmp_path):
    assert measure.read_answers(tmp_path) == ({}, [])
    (tmp_path / "_answer_key").mkdir()
    (tmp_path / "_answer_key" / "answer_key.csv").write_text("name,x\n1,2\n", encoding="utf-8")
    assert measure.read_answers(tmp_path) == ({}, ["name", "x"])
