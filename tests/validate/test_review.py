"""Human review sheet: CSV + images + HTML, stratified and deterministic."""
from __future__ import annotations

import csv
from collections import Counter

from dashguard.validate import build_review_sheet, reference_answer
from dashguard.validate.review import REVIEW_COLUMNS


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_review_sheet_files_and_columns(sample, tmp_path):
    csv_path = build_review_sheet(sample.items, tmp_path / "rev", n=36, seed=3)
    assert csv_path.name == "review.csv" and csv_path.is_file()
    rows = _read(csv_path)
    assert len(rows) == 36
    assert set(REVIEW_COLUMNS) <= set(rows[0])
    for r in rows:
        assert (csv_path.parent / r["image_file"]).is_file() and r["image_file"].startswith("images/")
        assert r["question"] and r["reference_answer"]
        assert r["question_clear(y/n)"] == "" and r["answer_correct(y/n)"] == ""  # left for the human
    html = (csv_path.parent / "review_index.html").read_text(encoding="utf-8")
    assert html.count("<img") == 36 and "Reference answer" in html
    assert len(list((csv_path.parent / "images").glob("*.png"))) == 36


def test_review_sheet_is_stratified_and_deterministic(sample, tmp_path):
    a = _read(build_review_sheet(sample.items, tmp_path / "a", n=48, seed=11))
    b = _read(build_review_sheet(sample.items, tmp_path / "b", n=48, seed=11))
    assert [r["task_id"] for r in a] == [r["task_id"] for r in b]
    c = _read(build_review_sheet(sample.items, tmp_path / "c", n=48, seed=12))
    assert [r["task_id"] for r in a] != [r["task_id"] for r in c]
    kinds = Counter(r["kind"] for r in a)
    faults = {"value_mismatch", "label_geometry_mismatch", "blank_panel", "status_threshold_mismatch", "legend_swap", "none"}
    assert faults <= set(kinds), set(kinds)  # every audit stratum is represented, incl. clean controls
    assert len({r["kind"] for r in a if r["family"] == "probe"}) >= 6
    assert len({r["task_id"] for r in a}) == 48


def test_reference_answers_are_plain_language_and_match_the_truth(sample):
    seen = set()
    for t, spec, _m, _p in sample.items:
        s = reference_answer(t, spec)
        assert isinstance(s, str) and len(s) > 25, s
        if t.family == "probe":
            a, flat = t.answer, s.replace(",", "")
            if a.kind.value == "number":
                assert f"{float(a.value):.0f}" in flat or f"{float(a.value):.2f}".rstrip("0").rstrip(".") in flat, (s, a.value)
            elif a.kind.value == "count":
                assert str(int(a.value)) in flat, (s, a.value)
            elif a.kind.value == "bool":
                assert ("True" if a.value else "False") in s
            else:
                assert str(a.value) in s, (s, a.value)
        if t.family == "audit" and t.fault is not None and t.fault.fault_type.value not in seen:
            seen.add(t.fault.fault_type.value)
            assert t.fault.fault_type.value in s and "Faulty panel" in s
    assert len(seen) == 5


def test_review_sheet_small_and_empty_inputs(sample, tmp_path):
    assert len(_read(build_review_sheet(sample.items[:3], tmp_path / "s", n=50, seed=0))) == 3
    assert _read(build_review_sheet([], tmp_path / "e", n=5, seed=0)) == []
