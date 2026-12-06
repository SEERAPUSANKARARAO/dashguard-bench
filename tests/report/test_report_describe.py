"""describe_answer / describe_evidence for every fault type and every answer kind."""
from __future__ import annotations

import pytest

from dashguard.models import (
    AnswerKind, AnswerSpec, AuditTruth, DashboardSpec, FaultRecord, FaultType, Task,
)
from dashguard.io import read_jsonl
from dashguard.report.describe import (
    approx_num, describe_answer, describe_evidence, describe_question, fault_label, fmt_num,
)

FT = FaultType


def _audit_task(truth: AuditTruth, fault=None, tid="a1") -> Task:
    return Task(task_id=tid, family="audit", question="q", answer=AnswerSpec(kind=AnswerKind.AUDIT, value=truth.model_dump(mode="json")),
                spec_id="s", image_path="images/s.png", group_id="g", fault=fault)


FAULTS = {
    FT.VALUE_MISMATCH: dict(widget_title="Net sales split by store", element=None, evidence=["w1", "w5"],
                            details={"metric_id": "net_sales", "true_value": 169042.0, "shown_value": 113778.0, "slot": "chart.annotation",
                                     "true_text": "Total: 169,042 USD", "shown_text": "Total: 113,778 USD", "rel_diff": 0.33}),
    FT.LABEL_GEOMETRY_MISMATCH: dict(widget_title="Orders split by store", element="Harbor Mall", evidence=["w5"],
                                     details={"category": "Harbor Mall", "drawn_value": 14583.05, "printed_value": 11238.0,
                                              "gap_frac_of_axis": 0.223, "changed": "geometry"}),
    FT.BLANK_PANEL: dict(widget_title="Units sold and returns per region", element=None, evidence=["w1", "w3"],
                         details={"metric_ids": ["units_sold"], "widget_kind": "table"}),
    FT.STATUS_THRESHOLD_MISMATCH: dict(widget_title="Line OEE status", element="Line E", evidence=["w1"],
                                       details={"item": "Line E", "value": 66.5, "true_state": "warn", "drawn_state": "ok",
                                                "rule_text": "green OK > 75% | amber WARN 65-75% | red ALERT < 65%"}),
    FT.LEGEND_SWAP: dict(widget_title="Cancellations trend by daypart", element="Afternoon", evidence=["w5"],
                         details={"swapped_names": ["Morning", "Afternoon"], "series_colors": {"Morning": "s1", "Afternoon": "s4"},
                                  "legend_colors": {"Morning": "s4", "Afternoon": "s1"}}),
}


def _fault(ft: FT) -> FaultRecord:
    f = FAULTS[ft]
    return FaultRecord(fault_type=ft, widget_id="w2", widget_title=f["widget_title"], element=f["element"],
                       evidence_widget_ids=f["evidence"], details=f["details"], magnitude=0.5)


@pytest.mark.parametrize("ft", list(FAULTS))
def test_every_fault_type_task_without_spec(ft):
    f = _fault(ft)
    truth = AuditTruth(consistent=False, fault_type=ft, faulty_widget=f.widget_title, faulty_element=f.element)
    task = _audit_task(truth, f)
    s = describe_answer(task)
    assert s.startswith("Faulty panel: " + f.widget_title)
    assert "None" not in s and "{" not in s and s.endswith(".")
    assert describe_answer(f) == s  # FaultRecord entry point gives the same sentence
    assert describe_evidence(task)  # non-empty


def test_label_geometry_sentence_matches_spec_example():
    s = describe_answer(_fault(FT.LABEL_GEOMETRY_MISMATCH))
    assert "bar Harbor Mall: printed 11,238 but drawn height about 14,600" in s
    assert "22%" in s


def test_value_mismatch_names_both_numbers():
    s = describe_answer(_fault(FT.VALUE_MISMATCH))
    assert "113,778" in s and "169,042" in s and "33%" in s


def test_status_uses_colour_words():
    s = describe_answer(_fault(FT.STATUS_THRESHOLD_MISMATCH))
    assert "amber" in s and "green" in s and "Line E" in s and "66.5" in s


def test_legend_swap_names_colours():
    s = describe_answer(_fault(FT.LEGEND_SWAP))
    assert "Morning" in s and "Afternoon" in s and "blue" in s and "cyan" in s


def test_clean_audit_and_truth_and_answerspec_entry_points():
    truth = AuditTruth(consistent=True, fault_type=FT.NONE)
    task = _audit_task(truth)
    assert "internally consistent" in describe_answer(task)
    assert "internally consistent" in describe_answer(truth)
    assert "internally consistent" in describe_answer(task.answer)
    assert "No fault" in describe_answer(FaultRecord(fault_type=FT.NONE))
    assert "Every repeated figure agrees" in describe_evidence(task)
    ft = AuditTruth(consistent=False, fault_type=FT.BLANK_PANEL, faulty_widget="Orders", faulty_element="x")
    assert describe_answer(ft) == "Faulty panel: Orders, element x (Blank panel)."


def _probe(ptype, kind, value, meta, **kw) -> Task:
    return Task(task_id="p", family="probe", probe_type=ptype, question="Q?", answer=AnswerSpec(kind=kind, value=value, **kw),
                spec_id="s", image_path="images/s.png", group_id="g", meta=meta)


PROBES = [
    ("read_kpi", AnswerKind.NUMBER, 24884.0, {"widget_title": "Units produced"}, dict(unit_hint="units"), "Units produced"),
    ("table_lookup", AnswerKind.NUMBER, 1.7, {"widget_title": "T", "row": "Pumps", "column": "Defect", "cell_text": "1.7"}, {}, "Pumps"),
    ("table_argmax", AnswerKind.CHOICE, "Metro", {"widget_title": "T", "column": "Orders", "extreme": "max"}, {}, "highest"),
    ("table_count_above", AnswerKind.COUNT, 3, {"widget_title": "T", "column": "Orders", "threshold": 100}, {}, "3 row(s)"),
    ("bar_read_value", AnswerKind.NUMBER, 5176.0, {"widget_title": "B", "category": "Brackets"}, dict(tolerance_abs=600.0, unit_hint="units"), "about 5,176 units"),
    ("bar_argmax", AnswerKind.CHOICE, "Welder 2", {"widget_title": "B", "extreme": "min"}, {}, "shortest"),
    ("bar_compare", AnswerKind.BOOL, False, {"widget_title": "B", "a": "X", "b": "Y"}, {}, "shorter"),
    ("bar_compare", AnswerKind.BOOL, True, {"widget_title": "B", "a": "X", "b": "Y"}, {}, "taller"),
    ("line_peak", AnswerKind.CHOICE, "May", {"widget_title": "L", "series": "S", "extreme": "max"}, {}, "highest value at"),
    ("line_value_at", AnswerKind.NUMBER, 1171.0, {"widget_title": "L", "series": "S", "x_label": "29 Aug"}, dict(unit_hint="USD"), "1,171 USD"),
    ("line_series_colour", AnswerKind.CHOICE, "orange", {"widget_title": "L", "series": "Evening"}, {}, "is orange"),
    ("status_count", AnswerKind.COUNT, 2, {"widget_title": "P", "colour": "amber"}, {}, "amber"),
    ("status_colour_of", AnswerKind.CHOICE, "red", {"widget_title": "P", "item": "Mill 1"}, {}, "Mill 1"),
]


@pytest.mark.parametrize("ptype,kind,value,meta,kw,needle", PROBES)
def test_every_probe_type_and_answer_kind(ptype, kind, value, meta, kw, needle):
    t = _probe(ptype, kind, value, meta, **kw)
    s = describe_answer(t)
    assert needle in s and s.endswith(".") and "None" not in s and "{" not in s
    assert describe_evidence(t) and describe_question(t) == "Q?"


@pytest.mark.parametrize("kind,value,expect", [
    (AnswerKind.BOOL, True, "true"), (AnswerKind.NUMBER, 12.5, "12.5"), (AnswerKind.COUNT, 4, "4"),
    (AnswerKind.CHOICE, "blue", "blue"), (AnswerKind.TEXT, "free text", "free text")])
def test_generic_fallback_per_answer_kind(kind, value, expect):
    t = _probe("unknown_probe", kind, value, {})  # no meta: generic sentence
    assert expect in describe_answer(t)
    assert expect in describe_answer(t.answer)


def test_number_helpers():
    assert fmt_num(11238) == "11,238" and fmt_num(1.50) == "1.5" and fmt_num(None) == "?"
    assert approx_num(14583.05) == "14,600" and approx_num(0.04321) == "0.0432"
    assert fault_label("none") == "Clean (no fault)" and fault_label(FT.LEGEND_SWAP) == "Legend swap"


def test_on_real_dataset_with_specs(base_run):
    """Every task of a real built dataset gets a clean sentence; faulty audits name their panel."""
    ds = base_run / "dataset"
    seen = set()
    for t in read_jsonl(ds / "tasks.jsonl", Task):
        spec = DashboardSpec.model_validate_json((ds / "specs" / f"{t.spec_id}.json").read_text())
        s = describe_answer(t, spec)
        assert s and "None" not in s and "{" not in s and "TODO" not in s
        if t.family == "audit" and t.fault is not None:
            assert t.fault.widget_title in s
            seen.add(t.fault.fault_type)
        assert describe_evidence(t, spec)
    assert seen == {f for f in FaultType if f is not FaultType.NONE}
