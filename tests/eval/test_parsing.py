from __future__ import annotations

import pytest

from dashguard.eval.parsing import (
    extract_json_object,
    match_choice,
    norm_fault_type,
    norm_text,
    parse_answer,
    to_bool,
    to_number,
)
from dashguard.models import AnswerKind, BlindItem


def it(kind, options=None) -> BlindItem:
    return BlindItem(task_id="t", image="x", question="q", answer_kind=kind, options=options)


AUDIT = it(AnswerKind.AUDIT)
CLEAN = {"consistent": True, "fault_type": "none", "faulty_widget": None, "faulty_element": None}


def audit(raw):
    out = parse_answer(raw, AUDIT)
    assert out is not None, raw
    return out


# ------------------------------------------------------------------ AUDIT
def test_audit_clean_json():
    out = audit('{"consistent": false, "fault_type": "value_mismatch", "faulty_widget": "Daily Output", '
                '"faulty_element": null, "explanation": "KPI says 1,250, table 1,350"}')
    assert out == {"consistent": False, "fault_type": "value_mismatch", "faulty_widget": "Daily Output",
                   "faulty_element": None, "explanation": "KPI says 1,250, table 1,350"}


@pytest.mark.parametrize("raw", [
    '```json\n{"consistent": false, "fault_type": "legend_swap", "faulty_widget": "Trend", "faulty_element": "North"}\n```',
    '```\n{"consistent": false, "fault_type": "legend_swap", "faulty_widget": "Trend", "faulty_element": "North"}\n```',
    'Sure! Here you go:\n{"consistent": false, "fault_type": "legend_swap", "faulty_widget": "Trend", "faulty_element": "North"}\nAnything else?',
    '{"consistent": false, "fault_type": "legend_swap", "faulty_widget": "Trend", "faulty_element": "North",}',
    "{'consistent': False, 'fault_type': 'legend_swap', 'faulty_widget': 'Trend', 'faulty_element': 'North'}",
    '{consistent: false, fault_type: legend_swap, faulty_widget: Trend, faulty_element: North}',
    '“{“consistent”: false, “fault_type”: “legend_swap”, “faulty_widget”: “Trend”, “faulty_element”: “North”}”',
    '[{"consistent": false, "fault_type": "legend_swap", "faulty_widget": "Trend", "faulty_element": "North"}]',
    '{"result": {"consistent": false, "fault_type": "legend_swap", "faulty_widget": "Trend", "faulty_element": "North"}}',
    '{"Consistent": "False", "Fault_Type": "Legend Swap", "Faulty_Widget": "Trend", "Faulty_Element": "North"}',
])
def test_audit_messy_formats_give_same_answer(raw):
    out = audit(raw)
    assert (out["consistent"], out["fault_type"], out["faulty_widget"], out["faulty_element"]) == (
        False, "legend_swap", "Trend", "North")


def test_audit_last_object_with_expected_keys_wins_over_prose_braces_and_earlier_drafts():
    raw = ('First draft {"consistent": true, "fault_type": "none"}. On reflection {not json}. '
           'Final: {"consistent": false, "fault_type": "blank_panel", "faulty_widget": "Orders"}')
    out = audit(raw)
    assert out["consistent"] is False and out["fault_type"] == "blank_panel"


def test_audit_python_literals_and_none_strings():
    out = audit("Answer: {'consistent': True, 'fault_type': None, 'faulty_widget': None, 'faulty_element': 'N/A'}")
    assert out["consistent"] is True and out["fault_type"] == "none"
    assert out["faulty_widget"] is None and out["faulty_element"] is None


@pytest.mark.parametrize("val,expected", [("no", False), ("No.", False), ("yes", True), ("true", True),
                                          ("False", False), ("inconsistent", False), (0, False), (1, True)])
def test_audit_consistent_flag_variants(val, expected):
    import json
    out = audit(json.dumps({"consistent": val, "fault_type": "none" if expected else "legend_swap"}))
    assert out["consistent"] is expected


@pytest.mark.parametrize("raw,expected", [
    ("Value Mismatch", "value_mismatch"), ("value-mismatch", "value_mismatch"),
    ("label_geometry_mismatch (bar label)", "label_geometry_mismatch"),
    ("NONE", "none"), ("no fault", "none"), (None, None), ("something_new", "something_new"),
    (["legend_swap", "blank_panel"], "legend_swap"),
])
def test_fault_type_normalisation(raw, expected):
    assert norm_fault_type(raw) == expected


def test_audit_infers_consistent_from_fault_type_and_vice_versa():
    assert audit('{"fault_type": "status_threshold_mismatch", "faulty_widget": "Alerts"}')["consistent"] is False
    assert audit('{"fault_type": "none"}')["consistent"] is True
    out = audit('{"consistent": true}')
    assert out["fault_type"] == "none"


def test_audit_widget_with_quotes_and_apostrophes_survives():
    out = audit('{"consistent": false, "fault_type": "blank_panel", "faulty_widget": "Customer\'s \\"Orders\\"", '
                '"explanation": "empty, really: yes"}')
    assert out["faulty_widget"] == 'Customer\'s "Orders"'
    assert out["explanation"] == "empty, really: yes"


@pytest.mark.parametrize("raw", ["", "   ", None, "The dashboard is faulty.", "{}", "{not json at all",
                                 '{"explanation": "no verdict"}'])
def test_audit_unparseable_returns_none(raw):
    assert parse_answer(raw, AUDIT) is None


# ------------------------------------------------------------------ NUMBER
NUM = it(AnswerKind.NUMBER)


@pytest.mark.parametrize("raw,expected", [
    ('{"answer": 42}', 42.0), ('{"answer": 3.75}', 3.75), ('{"answer": "1,250"}', 1250.0),
    ('{"answer": 1,250}', 1250.0), ('{"answer": "1,250 units"}', 1250.0), ('{"answer": 12.5%}', 12.5),
    ('{"answer": "12.5 %"}', 12.5), ('{"answer": "$3.2"}', 3.2), ('{"answer": "−3.5"}', -3.5),
    ('{"answer": "twelve"}', 12.0), ('{"answer": "1 250"}', 1250.0), ('{"answer": "3,5"}', 3.5),
    ('{"answer": 12 units, "note": "x"}', 12.0), ('```json\n{"answer": 7}\n```', 7.0),
    ('Answer: 42.', 42.0), ('answer = 1,250', 1250.0), ("about 17", 17.0), ("```\n15\n```", 15.0),
    ('{"value": 9}', 9.0), ('{"Answer": "  8 "}', 8.0), ('{"answer": 1e3}', 1000.0),
    ('{"answer": "-0.5"}', -0.5), ('{"some_key": 6}', 6.0),
])
def test_number_parsing(raw, expected):
    assert parse_answer(raw, NUM) == {"answer": pytest.approx(expected)}


@pytest.mark.parametrize("raw", ['{"answer": [1, 2]}', '{"answer": null}', '{"answer": "many"}',
                                 "I think it is probably forty-two but I am not certain; "
                                 "there are many panels to consider here and the layout is dense.",
                                 '{"answer": true}', ""])
def test_number_failures(raw):
    assert parse_answer(raw, NUM) is None


def test_to_number_edge_cases():
    assert to_number(True) is None and to_number(None) is None and to_number(float("nan")) is None
    assert to_number(5) == 5.0 and to_number("1,234,567.5") == 1234567.5


# ------------------------------------------------------------------ COUNT / BOOL
COUNT = it(AnswerKind.COUNT)
BOOL = it(AnswerKind.BOOL)


@pytest.mark.parametrize("raw,expected", [('{"answer": 3}', 3), ('{"answer": "3 lights"}', 3),
                                          ('{"answer": "three"}', 3), ('{"answer": 3.0}', 3),
                                          ('{"answer": "0"}', 0), ('Answer: 2', 2)])
def test_count_parsing(raw, expected):
    out = parse_answer(raw, COUNT)
    assert out == {"answer": expected} and isinstance(out["answer"], int)


@pytest.mark.parametrize("raw", ['{"answer": 2.5}', '{"answer": true}', '{"answer": "several"}'])
def test_count_rejects_non_integers(raw):
    assert parse_answer(raw, COUNT) is None


@pytest.mark.parametrize("raw,expected", [
    ('{"answer": true}', True), ('{"answer": false}', False), ('{"answer": True}', True),
    ('{"answer": "Yes, the first is larger"}', True), ('{"answer": "No."}', False),
    ('{"answer": "yes"}', True), ('{"answer": 0}', False), ("Answer: false", False),
    ('{"answer": "Not really"}', False),
])
def test_bool_parsing(raw, expected):
    assert parse_answer(raw, BOOL) == {"answer": expected}


@pytest.mark.parametrize("raw", ["maybe", '{"answer": "perhaps"}', '{"answer": 7}', '{"answer": null}'])
def test_bool_failures(raw):
    assert parse_answer(raw, BOOL) is None


def test_to_bool_direct():
    assert to_bool("Y") is True and to_bool("n") is False and to_bool([]) is None


# ------------------------------------------------------------------ CHOICE / TEXT
OPTS = ["Jan", "Feb", "Mar", "amber", "red", "Line 1", "Line 10", "Mar 2026 Q1"]
CH = it(AnswerKind.CHOICE, OPTS)


@pytest.mark.parametrize("raw,expected", [
    ('{"answer": "feb"}', "Feb"), ('{"answer": "FEB."}', "Feb"), ('{"answer": "  Jan  "}', "Jan"),
    ('{"answer": "The peak is in Feb"}', "Feb"), ('{"answer": "Amber (yellow)"}', "amber"),
    ('{"answer": "Line 10"}', "Line 10"), ('{"answer": "line 1"}', "Line 1"),
    ('{"answer": "\\"Red\\""}', "red"), ("Answer: red", "red"), ('{"answer": "A M B E R"}', None),
    ('{"answer": "mar 2026 q1"}', "Mar 2026 Q1"), ('{"answer": "Mar"}', "Mar"),
])
def test_choice_matching(raw, expected):
    out = parse_answer(raw, CH)
    assert (out["answer"] if out else None) == expected


@pytest.mark.parametrize("raw", ['{"answer": "teal"}', '{"answer": ""}', '{"answer": ["Jan"]}',
                                 '{"answer": "Jan or Feb"}'])
def test_choice_off_options_is_a_parse_failure(raw):
    assert parse_answer(raw, CH) is None


def test_choice_prefers_longest_containing_option_but_not_ambiguous_ones():
    assert match_choice("Line 10 is highest", ["Line 1", "Line 10"]) == "Line 10"
    assert match_choice("Jan and Feb", ["Jan", "Feb"]) is None


def test_text_parsing_strips():
    assert parse_answer('{"answer": "  North Region "}', it(AnswerKind.TEXT)) == {"answer": "North Region"}
    assert parse_answer('{"answer": ["x"]}', it(AnswerKind.TEXT)) is None


def test_norm_text():
    assert norm_text("  The “Daily-Output”, Panel! ") == "the daily output panel"
    assert norm_text(None) == "" and norm_text("A_B") == "a b"


def test_extract_json_object_returns_none_without_object():
    assert extract_json_object("no json here", ("answer",)) is None
