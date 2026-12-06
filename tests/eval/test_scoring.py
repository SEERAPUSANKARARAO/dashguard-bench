from __future__ import annotations

import json

import pytest

from dashguard.eval.scoring import load_responses, name_matches, score_response, score_responses
from dashguard.io import read_jsonl, write_jsonl
from dashguard.models import ModelResponse, TaskScore

from .fixtures import fixture_tasks, response, task_by_id

T = task_by_id()


def aud(consistent, ft="none", widget=None, element=None) -> str:
    return json.dumps({"consistent": consistent, "fault_type": ft, "faulty_widget": widget,
                       "faulty_element": element, "explanation": "x"})


def sc(task_id, raw, **kw):
    return score_response(T[task_id], response(task_id, raw, **kw))


# ------------------------------------------------------------------ audit
def test_perfect_faulty_audit():
    s = sc("g2-base-audit", aud(False, "label_geometry_mismatch", "Output by Line", "Line B"))
    assert s.correct and s.score == pytest.approx(1.0) and s.error_category is None
    assert s.components["detection"] and s.components["fault_class"] and s.components["widget"]
    assert s.components["element"] is True and s.components["element_applicable"] is True


def test_clean_audit_is_detection_only():
    ok = sc("g1-clean_twin-audit", aud(True))
    assert ok.correct and ok.score == 1.0 and ok.components["fault_class"] is None
    fa = sc("g1-clean_twin-audit", aud(False, "value_mismatch", "Line Summary"))
    assert not fa.correct and fa.score == 0.0 and fa.error_category == "false_alarm"


def test_missed_fault():
    s = sc("g2-base-audit", aud(True))
    assert (s.correct, s.score, s.error_category) == (False, 0.0, "missed_fault")
    assert s.components["detection"] is False and s.components["fault_class"] is False


def test_wrong_class_keeps_partial_credit():
    # detection .4 + widget .3 + element .1 = 0.8; class wrong
    s = sc("g2-base-audit", aud(False, "legend_swap", "Output by Line", "Line B"))
    assert not s.correct and s.error_category == "wrong_class" and s.score == pytest.approx(0.8)


def test_wrong_widget_keeps_partial_credit():
    # detection .4 + class .2 + element .1 = 0.7; widget wrong
    s = sc("g2-base-audit", aud(False, "label_geometry_mismatch", "Machine Status", "Line B"))
    assert not s.correct and s.error_category == "wrong_widget" and s.score == pytest.approx(0.7)


def test_wrong_element_is_still_correct_but_categorised():
    s = sc("g2-base-audit", aud(False, "label_geometry_mismatch", "Output by Line", "Line C"))
    assert s.correct and s.score == pytest.approx(0.9) and s.error_category == "wrong_element"
    assert s.components["element"] is False


def _legend_task(swapped):
    """g5 legend-swap audit with a hidden fault record that lists the swapped series pair."""
    t = T["g5-base-audit"]
    details = dict(t.fault.details)
    if swapped is not None:
        details["swapped_names"] = swapped
    return t.model_copy(update={"fault": t.fault.model_copy(update={"details": details})})


def _legend_score(task, element):
    raw = aud(False, "legend_swap", "Defect Trend", element)
    return score_response(task, response(task.task_id, raw))


def test_legend_swap_accepts_either_swapped_series():
    # A legend swap exchanges two series' colours; naming either one of the pair is a correct element.
    t = _legend_task(["North", "South"])
    assert t.fault.element == "North"
    for element in ("North", "South", "the South"):
        s = _legend_score(t, element)
        assert s.components["element"] is True and s.correct and s.score == pytest.approx(1.0)
    s = _legend_score(t, "East")  # a third series that was NOT swapped is still wrong
    assert s.components["element"] is False and s.correct and s.error_category == "wrong_element"
    assert s.score == pytest.approx(0.9)


def test_legend_swap_without_pair_record_keeps_single_element():
    t = _legend_task(None)
    assert _legend_score(t, "North").components["element"] is True
    assert _legend_score(t, "South").components["element"] is False


def test_pair_acceptance_is_legend_swap_only():
    # The same hidden details must not widen the element match for other fault types.
    t = T["g2-base-audit"]
    t = t.model_copy(update={"fault": t.fault.model_copy(
        update={"details": {**t.fault.details, "swapped_names": ["Line B", "Line C"]}})})
    s = score_response(t, response(t.task_id, aud(False, "label_geometry_mismatch", "Output by Line", "Line C")))
    assert s.components["element"] is False


def test_no_element_in_truth_renormalises_weights():
    assert sc("g1-base-audit", aud(False, "value_mismatch", "Line Summary")).score == pytest.approx(1.0)
    s = sc("g1-base-audit", aud(False, "value_mismatch", "Wrong Panel"))
    assert s.score == pytest.approx((0.4 + 0.2) / 0.9) and s.components["element"] is None
    s = sc("g1-base-audit", aud(False, "blank_panel", "Line Summary"))  # class wrong only
    assert s.score == pytest.approx((0.4 + 0.3) / 0.9)


def test_element_credit_requires_flagging_the_dashboard():
    s = sc("g2-base-audit", aud(True, "none", "Output by Line", "Line B"))  # says consistent but names things
    assert s.score == 0.0 and s.components["widget"] is False and s.components["element"] is False


@pytest.mark.parametrize("pred,expected", [
    ("Line Summary", True), ("line summary", True), ("  LINE   SUMMARY ", True), ('"Line Summary"', True),
    ("'Line Summary'", True), ("the \"Line Summary\" panel", True), ("Line-Summary", True),
    ("Line Summary table", True),            # alias / containment
    ("Line", False), ("Summary", False), ("Output by Line", False), (None, False), ("", False),
    ("Line Summary, Output by Line, Machine Status, Defect Trend", False),   # a list is not an answer
    ("Panel 4: Line Summary (the table at the bottom left)", False),          # too wordy
])
def test_widget_name_matching_via_scoring(pred, expected):
    s = sc("g1-base-audit", aud(False, "value_mismatch", pred))
    assert s.components["widget"] is expected


def test_alias_matching():
    t = T["g1-base-audit"]
    assert t.answer.value["widget_aliases"] == ["Line Summary table"]
    assert name_matches("line summary TABLE", "Line Summary table")
    assert not name_matches("Defect", "Defect Trend")
    assert name_matches("Defect Trend panel", "Defect Trend")
    assert not name_matches("A B C D E F", "A")  # slack is bounded for short names


def test_element_normalisation():
    assert sc("g4-base-audit", aud(False, "status_threshold_mismatch", "machine status", "press 2.")).components["element"]
    assert sc("g4-base-audit", aud(False, "status_threshold_mismatch", "Machine Status", "Press-2")).components["element"]
    assert not sc("g4-base-audit", aud(False, "status_threshold_mismatch", "Machine Status", "Press 1")).components["element"]


def test_error_categories_format_and_empty():
    fmt = sc("g1-base-audit", "I looked and the dashboard seems odd to me, but I cannot be more specific.")
    assert fmt.error_category == "format_error" and not fmt.correct and fmt.score == 0.0
    assert fmt.components["answered"] is False and fmt.components["detection"] is False
    emp = sc("g1-base-audit", "   ")
    assert emp.error_category == "empty"
    api = sc("g1-base-audit", "", error="TimeoutError: slow")
    assert api.error_category == "empty" and api.components["api_error"] is True
    probe = sc("g1-probe0-read_kpi", "")
    assert probe.error_category == "empty"


def test_raw_text_is_reparsed_but_parsed_dict_is_the_fallback():
    r = ModelResponse(task_id="g1-probe0-read_kpi", provider="p", model_id="m", raw_text='{"answer": 1250}',
                      parsed={"answer": 7}, parse_ok=True)
    assert score_response(T["g1-probe0-read_kpi"], r).correct  # stored parse is ignored when raw exists
    r2 = ModelResponse(task_id="g1-probe0-read_kpi", provider="p", model_id="m", raw_text="",
                       parsed={"answer": 1250}, parse_ok=True)
    assert score_response(T["g1-probe0-read_kpi"], r2).correct


# ------------------------------------------------------------------ probes
def ans(v) -> str:
    return json.dumps({"answer": v})


def test_number_exact_and_string_forms():
    assert sc("g1-probe0-read_kpi", ans(1250)).correct
    assert sc("g1-probe0-read_kpi", ans("1,250")).correct
    assert sc("g1-probe0-read_kpi", "Answer: 1250.0").correct
    wrong = sc("g1-probe0-read_kpi", ans(1251))
    assert not wrong.correct and wrong.error_category == "wrong_value"
    assert wrong.components["abs_error"] == 1.0 and wrong.components["rel_error"] == pytest.approx(1 / 1250)


def test_number_tolerance_abs_or_rel_either_suffices():
    # truth 420, abs 25, rel 5% (= 21): 440 passes by abs, 446 fails both, 444 abs ok (24)
    assert sc("g2-probe0-bar_read_value", ans(420)).correct
    assert sc("g2-probe0-bar_read_value", ans(444)).correct       # |24| <= 25
    assert sc("g2-probe0-bar_read_value", ans(395)).correct       # |25| <= 25 boundary
    assert not sc("g2-probe0-bar_read_value", ans(446)).correct   # 26 > 25 and > 21
    assert not sc("g2-probe0-bar_read_value", ans(0)).correct


def test_number_rel_only_and_abs_only_variants():
    t = T["g2-probe0-bar_read_value"].model_copy(deep=True)
    t.answer.tolerance_abs = None  # rel only: 5% of 420 = 21
    ok = score_response(t, response(t.task_id, ans(440)))
    bad = score_response(t, response(t.task_id, ans(442)))
    assert ok.correct and not bad.correct
    t.answer.tolerance_abs, t.answer.tolerance_rel = 2.0, None
    assert score_response(t, response(t.task_id, ans(422))).correct
    assert not score_response(t, response(t.task_id, ans(422.5))).correct


def test_count_exact_integer():
    assert sc("g3-probe0-status_count", ans(2)).correct
    assert sc("g3-probe0-status_count", ans("2 lights")).correct
    assert not sc("g3-probe0-status_count", ans(3)).correct
    assert sc("g3-probe0-status_count", ans(2.5)).error_category == "format_error"


def test_choice_normalised_accepted_and_off_option():
    assert sc("g2-probe1-bar_argmax", ans("line b")).correct
    assert sc("g2-probe1-bar_argmax", ans("The tallest is Line B.")).correct
    assert sc("g2-probe1-bar_argmax", ans("Line B (middle)")).correct  # accepted spelling
    wrong = sc("g2-probe1-bar_argmax", ans("Line A"))
    assert not wrong.correct and wrong.error_category == "wrong_value"
    assert sc("g2-probe1-bar_argmax", ans("Line Z")).error_category == "format_error"
    assert sc("g4-probe0-status_colour_of", ans("Amber")).correct
    assert not sc("g4-probe0-status_colour_of", ans("red")).correct


def test_text_normalised_and_accepted():
    assert sc("g1-probe1-table_lookup", ans("1,250")).correct
    assert sc("g1-probe1-table_lookup", ans("1250")).correct      # accepted + compact form
    assert sc("g1-probe1-table_lookup", ans(" 1 250 ")).correct
    assert not sc("g1-probe1-table_lookup", ans("1,350")).correct


def test_bool():
    assert sc("g5-probe0-bar_compare", ans(True)).correct
    assert sc("g5-probe0-bar_compare", ans("Yes")).correct
    wrong = sc("g5-probe0-bar_compare", ans(False))
    assert not wrong.correct and wrong.error_category == "wrong_value"
    assert sc("g5-probe0-bar_compare", ans("maybe")).error_category == "format_error"


def test_scores_carry_run_identity_and_mock_flag():
    s = sc("g1-probe0-read_kpi", ans(1250), provider="mock", model="x", condition="text_layer", is_mock=True)
    assert (s.provider, s.model_id, s.condition, s.is_mock) == ("mock", "x", "text_layer", True)


# ------------------------------------------------------------------ files
def test_score_responses_writes_scores_and_metrics_and_last_response_wins(tmp_path):
    tasks = fixture_tasks()
    write_jsonl(tmp_path / "tasks.jsonl", tasks)
    rows = [response("g1-probe0-read_kpi", ans(1)), response("g1-probe0-read_kpi", ans(1250)),
            response("g1-clean_twin-audit", aud(True)), response("not-a-task", ans(1))]
    write_jsonl(tmp_path / "responses.jsonl", rows)
    out = score_responses(tmp_path / "tasks.jsonl", tmp_path / "responses.jsonl", tmp_path / "out")
    scores = list(read_jsonl(out / "scores.jsonl", TaskScore))
    assert {s.task_id: s.correct for s in scores} == {"g1-probe0-read_kpi": True, "g1-clean_twin-audit": True}
    metrics = json.loads((out / "metrics.json").read_text())
    assert metrics["schema"] == "dashguard.metrics/1" and metrics["unknown_task_ids"] == ["not-a-task"]
    assert len(metrics["runs"]) == 1 and metrics["mock_runs"] == []
    assert len(load_responses(tmp_path / "responses.jsonl")) == 3


def test_score_responses_separates_runs_and_keeps_mock_apart(tmp_path):
    tasks = fixture_tasks()
    write_jsonl(tmp_path / "tasks.jsonl", tasks)
    rows = [response("g1-probe0-read_kpi", ans(1250), provider="anthropic", model="a"),
            response("g1-probe0-read_kpi", ans(1250), provider="mock", model="a", is_mock=True),
            response("g1-probe0-read_kpi", ans(1), provider="anthropic", model="b"),
            response("g1-probe0-read_kpi", ans(1250), provider="anthropic", model="a", condition="question_only")]
    write_jsonl(tmp_path / "responses.jsonl", rows)
    out = score_responses(tmp_path / "tasks.jsonl", tmp_path / "responses.jsonl", tmp_path / "o")
    metrics = json.loads((out / "metrics.json").read_text())
    assert sorted(r["label"] for r in metrics["runs"]) == [
        "anthropic/a/image", "anthropic/a/question_only", "anthropic/b/image"]
    assert [r["label"] for r in metrics["mock_runs"]] == ["mock/a/image [MOCK]"]
    assert all(not r["is_mock"] for r in metrics["runs"]) and metrics["mock_runs"][0]["banner"]
