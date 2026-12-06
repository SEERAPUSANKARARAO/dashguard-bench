from __future__ import annotations

import json

import pytest

from dashguard.eval.metrics import compute_metrics, compute_run_metrics, rate_entry, wilson_interval
from dashguard.eval.scoring import score_response

from .fixtures import fixture_tasks, response, task_by_id

TASKS = fixture_tasks()
T = task_by_id()


def aud(consistent, ft="none", widget=None, element=None) -> str:
    return json.dumps({"consistent": consistent, "fault_type": ft, "faulty_widget": widget,
                       "faulty_element": element, "explanation": "x"})


def ans(v) -> str:
    return json.dumps({"answer": v})


# One crafted run whose metrics are computed by hand in the comments of the tests below.
CRAFTED = {
    # faulty bases
    "g1-base-audit": aud(False, "value_mismatch", "Line Summary"),                                  # correct
    "g2-base-audit": aud(False, "legend_swap", "Output by Line", "Line B"),                         # wrong_class
    "g3-base-audit": aud(True),                                                                      # missed_fault
    "g4-base-audit": aud(False, "status_threshold_mismatch", "Machine Status", "Press 1"),          # correct, element wrong
    "g5-base-audit": aud(False, "legend_swap", "Output by Line", "North"),                          # wrong_widget
    # clean twins + clean control
    "g1-clean_twin-audit": aud(True), "g2-clean_twin-audit": aud(False, "blank_panel", "Some Panel"),  # false_alarm
    "g3-clean_twin-audit": aud(True), "g4-clean_twin-audit": aud(True), "g5-clean_twin-audit": aud(True),
    "g6-base-audit": aud(True),
    # restyled twins
    "g1-restyled-audit": aud(False, "value_mismatch", "Line Summary"),
    "g2-restyled-audit": aud(False, "label_geometry_mismatch", "Output by Line", "Line B"),
    # probes
    "g1-probe0-read_kpi": ans(1250), "g1-probe1-table_lookup": ans("1,250"),
    "g2-probe0-bar_read_value": ans(420), "g2-probe1-bar_argmax": ans("Line Z"),                    # format_error
    "g3-probe0-status_count": ans(3),                                                                # wrong_value
    "g4-probe0-status_colour_of": ans("amber"), "g5-probe0-bar_compare": ans(True),
}


def run_scores(raws: dict[str, str], **kw):
    return [score_response(T[tid], response(tid, raw, **kw)) for tid, raw in raws.items()]


@pytest.fixture(scope="module")
def crafted():
    assert set(CRAFTED) == set(T)
    return compute_metrics(TASKS, run_scores(CRAFTED))["runs"][0]


# ------------------------------------------------------------------ Wilson
@pytest.mark.parametrize("k,n,lo,hi", [(5, 10, 0.2366, 0.7634), (0, 10, 0.0, 0.2775),
                                       (10, 10, 0.7225, 1.0), (8, 10, 0.4902, 0.9433)])
def test_wilson_known_values(k, n, lo, hi):
    got = wilson_interval(k, n)
    assert got[0] == pytest.approx(lo, abs=1e-3) and got[1] == pytest.approx(hi, abs=1e-3)


def test_wilson_properties():
    assert wilson_interval(0, 0) == (0.0, 1.0)
    for n in (1, 5, 37, 400):
        for k in range(0, n + 1, max(1, n // 7)):
            lo, hi = wilson_interval(k, n)
            assert 0.0 <= lo <= k / n <= hi <= 1.0
    assert (wilson_interval(50, 100)[1] - wilson_interval(50, 100)[0]) < (
        wilson_interval(5, 10)[1] - wilson_interval(5, 10)[0])  # more data, tighter interval
    assert rate_entry(0, 0) == {"n": 0, "k": 0, "rate": None, "ci_low": None, "ci_high": None}


# ------------------------------------------------------------------ hand-computed numbers
def test_overall_and_family_accuracy(crafted):
    # audits correct: g1,g4 bases + twins g1,g3,g4,g5 + g6 + restyled g1,g2 = 9/13 ; probes 5/7 ; total 14/20
    o = crafted["overall"]
    assert (o["n"], o["correct"], o["accuracy"]) == (20, 14, 0.7)
    lo, hi = wilson_interval(14, 20)
    assert (o["ci_low"], o["ci_high"]) == pytest.approx((lo, hi))
    assert crafted["by_family"]["audit"]["correct"] == 9 and crafted["by_family"]["audit"]["n"] == 13
    assert crafted["by_family"]["probe"]["correct"] == 5 and crafted["by_family"]["probe"]["n"] == 7
    assert crafted["n_scored"] == 20 and crafted["coverage"]["rate"] == 1.0


def test_detection_precision_recall_macro_f1(crafted):
    d = crafted["detection"]
    # faulty audits: 7 (5 bases + 2 restyled): flagged 6 (TP), missed 1 (FN); clean: 6, false alarm 1 (FP), TN 5
    assert (d["tp"], d["fn"], d["fp"], d["tn"]) == (6, 1, 1, 5)
    assert d["faulty"]["precision"] == pytest.approx(6 / 7) and d["faulty"]["recall"] == pytest.approx(6 / 7)
    assert d["faulty"]["f1"] == pytest.approx(6 / 7)
    assert d["consistent"]["precision"] == pytest.approx(5 / 6) and d["consistent"]["recall"] == pytest.approx(5 / 6)
    assert d["macro_f1"] == pytest.approx((6 / 7 + 5 / 6) / 2)
    assert d["accuracy"] == pytest.approx(11 / 13)
    assert d["faulty"]["support"] == 7 and d["consistent"]["support"] == 6


def test_clean_false_positive_rate(crafted):
    f = crafted["clean_false_positive_rate"]
    assert (f["n"], f["k"]) == (6, 1) and f["rate"] == pytest.approx(1 / 6)


def test_localisation_accuracy(crafted):
    loc = crafted["localisation"]
    # flagged faulty audits: 6 ; widget right in 5 (g5 base named the wrong panel)
    assert (loc["given_detected"]["n"], loc["given_detected"]["k"]) == (6, 5)
    assert loc["given_detected"]["rate"] == pytest.approx(5 / 6)
    assert (loc["of_all_faulty"]["n"], loc["of_all_faulty"]["k"]) == (7, 5)


def test_classification_macro_f1(crafted):
    c = crafted["classification"]
    # classes: value_mismatch tp2 -> F1 1 ; label_geometry tp1 fn1 -> 2/3 ; blank_panel missed -> 0 ;
    # status tp1 -> 1 ; legend_swap tp1 fp1 -> 2/3  => macro = (1 + 2/3 + 0 + 1 + 2/3) / 5
    pc = c["per_class"]
    assert pc["value_mismatch"]["f1"] == pytest.approx(1.0) and pc["blank_panel"]["f1"] == 0.0
    assert pc["label_geometry_mismatch"]["f1"] == pytest.approx(2 / 3)
    assert pc["legend_swap"]["f1"] == pytest.approx(2 / 3) and pc["legend_swap"]["precision"] == pytest.approx(0.5)
    assert c["macro_f1"] == pytest.approx((1 + 2 / 3 + 0 + 1 + 2 / 3) / 5)
    assert c["accuracy"]["k"] == 5 and c["accuracy"]["n"] == 7
    assert c["confusion"]["blank_panel"] == {"none": 1}


def test_relevant_change_sensitivity(crafted):
    s = crafted["relevant_change_sensitivity"]
    # pairs g1..g5: g1 yes, g2 no (twin false alarm), g3 no (missed), g4 yes, g5 yes
    assert (s["n_pairs"], s["n_sensitive"]) == (5, 3) and s["rate"] == pytest.approx(0.6)
    assert s["base_flag_rate"]["k"] == 4 and s["twin_false_alarm_rate"]["k"] == 1
    assert s["both_correct"]["k"] == 2  # g1 and g4 (g5's base named the wrong panel)
    assert s["by_fault_type"]["value_mismatch"]["rate"] == 1.0 and s["by_fault_type"]["blank_panel"]["rate"] == 0.0
    assert s["n_unanswered_pairs"] == 0


def test_irrelevant_change_invariance(crafted):
    i = crafted["irrelevant_change_invariance"]
    # g1: base and restyled answers identical -> invariant ; g2: base said legend_swap, restyled said
    # label_geometry_mismatch -> not invariant even though the widget agrees
    assert (i["n_pairs"], i["n_invariant"]) == (2, 1) and i["rate"] == pytest.approx(0.5)
    assert i["correctness_agreement"]["k"] == 1  # g2: base wrong, restyled right
    assert i["by_fault_type"]["value_mismatch"]["rate"] == 1.0


def test_error_categories_and_parse_failures(crafted):
    assert crafted["error_categories"] == {"false_alarm": 1, "format_error": 1, "missed_fault": 1,
                                           "wrong_class": 1, "wrong_value": 1, "wrong_widget": 1}
    assert crafted["wrong_element_on_correct"] == 1  # g4 base: correct verdict, wrong element
    p = crafted["parse_failure_rate"]
    assert (p["n"], p["k"]) == (20, 1) and p["rate"] == pytest.approx(0.05)
    assert crafted["api_error_rate"]["k"] == 0


def test_breakdowns(crafted):
    ft = crafted["by_fault_type"]
    assert ft["none"]["n"] == 6 and ft["none"]["correct"] == 5
    assert (ft["value_mismatch"]["n"], ft["value_mismatch"]["correct"]) == (2, 2)
    assert (ft["label_geometry_mismatch"]["n"], ft["label_geometry_mismatch"]["correct"]) == (2, 1)
    assert (ft["blank_panel"]["n"], ft["blank_panel"]["correct"]) == (1, 0)
    assert set(ft) == {"none", "value_mismatch", "label_geometry_mismatch", "blank_panel",
                       "status_threshold_mismatch", "legend_swap"}
    pt = crafted["by_probe_type"]
    assert pt["bar_argmax"]["correct"] == 0 and pt["read_kpi"]["correct"] == 1 and len(pt) == 7
    # manufacturing: g1 (5 tasks, all correct) + g2 (5 tasks, correct: restyled + bar_read) = 7/10
    dom = crafted["by_domain"]["manufacturing"]
    assert (dom["n"], dom["correct"]) == (10, 7)
    assert set(crafted["by_domain"]) == {"manufacturing", "retail", "logistics"}
    assert set(crafted["by_theme"]) == {"light", "dark", "contrast", "warm"}
    assert set(crafted["by_difficulty"]) == {"1", "2"}
    assert crafted["by_capability"]["cross_widget_reconciliation"]["n"] == 13
    assert crafted["by_capability"]["counting"]["n"] == 1
    assert set(crafted["by_visual_dependence"]) == {"text", "visual", "mixed"}
    assert crafted["by_variant"]["restyled"]["n"] == 2


def test_every_breakdown_interval_contains_its_accuracy(crafted):
    for key, block in crafted.items():
        if key.startswith(("by_", "audit_by_")):
            for entry in block.values():
                assert entry["ci_low"] <= entry["accuracy"] <= entry["ci_high"]
                assert entry["correct"] <= entry["n"]


def test_optional_meta_breakdowns_are_empty_without_meta():
    tasks = [t.model_copy(update={"meta": {}}) for t in TASKS]
    run = compute_metrics(tasks, run_scores(CRAFTED))["runs"][0]
    assert run["by_domain"] == {} and run["by_theme"] == {}


# ------------------------------------------------------------------ sensitivity / invariance edge cases
def test_unanswered_members_count_as_not_sensitive_and_not_invariant():
    raws = dict(CRAFTED)
    raws["g1-clean_twin-audit"] = "I cannot tell from this picture whether anything is wrong, sorry."
    raws["g1-restyled-audit"] = ""
    run = compute_metrics(TASKS, run_scores(raws))["runs"][0]
    s, i = run["relevant_change_sensitivity"], run["irrelevant_change_invariance"]
    assert s["n_sensitive"] == 2 and s["n_unanswered_pairs"] == 1 and s["n_pairs"] == 5
    assert i["n_invariant"] == 0 and i["n_unanswered_pairs"] == 1 and i["n_pairs"] == 2
    # parse failures: the unanswered twin audit, the empty restyled audit and bar_argmax ("Line Z")
    assert run["parse_failure_rate"]["k"] == 3
    # an unanswered clean audit is a wrong decision (strict): FP (g2 false alarm + g1 twin), not TN
    assert run["detection"]["fp"] == 2 and run["detection"]["tn"] == 4
    # an unanswered faulty audit is a missed fault (FN): g3 base + g1 restyled
    assert run["detection"]["fn"] == 2


def test_sensitive_pair_needs_flagged_base_and_consistent_twin():
    # model that always says "faulty": base flagged but twin flagged too -> never sensitive
    raws = {tid: (aud(False, "value_mismatch", "Line Summary") if "audit" in tid else ans(0)) for tid in T}
    run = compute_metrics(TASKS, run_scores(raws))["runs"][0]
    assert run["relevant_change_sensitivity"]["n_sensitive"] == 0
    assert run["relevant_change_sensitivity"]["base_flag_rate"]["rate"] == 1.0
    assert run["clean_false_positive_rate"]["rate"] == 1.0
    # and a model that always says "consistent": never flags the base either
    raws = {tid: (aud(True) if "audit" in tid else ans(0)) for tid in T}
    run = compute_metrics(TASKS, run_scores(raws))["runs"][0]
    assert run["relevant_change_sensitivity"]["n_sensitive"] == 0
    assert run["detection"]["faulty"]["recall"] == 0.0 and run["detection"]["faulty"]["precision"] is None
    assert run["clean_false_positive_rate"]["rate"] == 0.0
    assert run["detection"]["macro_f1"] == pytest.approx((0.0 + (2 * 6) / (2 * 6 + 7)) / 2)


def test_invariance_ignores_correctness_and_surface_differences():
    raws = dict(CRAFTED)
    wrong_same = aud(False, "blank_panel", "The Wrong Panel")
    raws["g1-base-audit"] = wrong_same
    raws["g1-restyled-audit"] = aud(False, "Blank Panel", "  the wrong PANEL ")  # same up to normalisation
    run = compute_metrics(TASKS, run_scores(raws))["runs"][0]
    assert run["irrelevant_change_invariance"]["by_fault_type"]["value_mismatch"]["rate"] == 1.0


# ------------------------------------------------------------------ run identity, mock separation, baselines
def test_runs_are_keyed_by_provider_model_condition_and_mock_flag():
    real = run_scores(CRAFTED, provider="anthropic", model="m1")
    other = run_scores(CRAFTED, provider="anthropic", model="m1", condition="question_only")
    mock = run_scores({k: v for k, v in CRAFTED.items() if "audit" in k}, provider="mock", model="m1", is_mock=True)
    out = compute_metrics(TASKS, real + other + mock)
    assert [r["key"] for r in out["runs"]] == [
        {"provider": "anthropic", "model_id": "m1", "condition": "image", "is_mock": False},
        {"provider": "anthropic", "model_id": "m1", "condition": "question_only", "is_mock": False}]
    assert len(out["mock_runs"]) == 1
    mr = out["mock_runs"][0]
    assert mr["is_mock"] and mr["kind"] == "mock" and mr["label"].endswith("[MOCK]") and "NOT a model result" in mr["banner"]
    assert mr["n_scored"] == 13 and out["runs"][0]["n_scored"] == 20  # never merged
    assert all(r["banner"] is None and r["kind"] == "model" for r in out["runs"])
    assert "never be merged" in out["notice"]


def test_same_provider_name_with_mock_flag_does_not_merge():
    a = run_scores(CRAFTED, provider="x", model="m", is_mock=False)
    b = run_scores(CRAFTED, provider="x", model="m", is_mock=True)
    out = compute_metrics(TASKS, a + b)
    assert len(out["runs"]) == 1 and len(out["mock_runs"]) == 1


def test_baseline_rows_are_kind_baseline_not_mock():
    out = compute_metrics(TASKS, run_scores({tid: aud(True) for tid in T if "audit" in tid},
                                            provider="baseline:always_consistent", model="baseline"))
    run = out["runs"][0]
    assert run["kind"] == "baseline" and not run["is_mock"] and out["mock_runs"] == []


def test_compute_run_metrics_rejects_mixed_runs_and_duplicates_last_wins():
    mixed = run_scores(CRAFTED, model="a")[:2] + run_scores(CRAFTED, model="b")[:2]
    with pytest.raises(ValueError):
        compute_run_metrics(TASKS, mixed)
    s1 = run_scores({"g1-probe0-read_kpi": ans(1)})
    s2 = run_scores({"g1-probe0-read_kpi": ans(1250)})
    run = compute_run_metrics(TASKS, s1 + s2)
    assert run["overall"]["n"] == 1 and run["overall"]["correct"] == 1


def test_api_errors_are_reported_separately_from_parse_failures():
    rows = [score_response(T["g1-probe0-read_kpi"], response("g1-probe0-read_kpi", "", error="Timeout: x")),
            score_response(T["g1-probe1-table_lookup"], response("g1-probe1-table_lookup", "no idea at all, honestly, I really do not know what the table total could be here"))]
    run = compute_run_metrics(TASKS, rows)
    assert run["api_error_rate"]["k"] == 1 and run["parse_failure_rate"]["k"] == 1
    assert run["error_categories"] == {"empty": 1, "format_error": 1}


def test_json_serialisable_and_deterministic():
    a = compute_metrics(TASKS, run_scores(CRAFTED))
    b = compute_metrics(TASKS, run_scores(CRAFTED))
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
