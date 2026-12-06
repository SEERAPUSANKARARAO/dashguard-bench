"""Hand-computed unit tests for the pure truth functions (incl. tie / ambiguity rejection)."""
from __future__ import annotations

import pytest

from dashguard.models import StatusItem
from dashguard.tasks import truth

from .fixtures import make_kpi, make_status, make_table


@pytest.mark.parametrize("text,expected", [
    ("1,250", 1250.0), ("3.2%", 3.2), ("$12,400.50", 12400.5), ("-4", -4.0), ("42 h", 42.0),
    ("−5.5", -5.5), ("Total: 1,250 units", 1250.0), ("n/a", None), ("", None),
])
def test_parse_number(text, expected):
    assert truth.parse_number(text) == expected


@pytest.mark.parametrize("text", ["1.2M", "3 k", "12B", "5 K"])
def test_parse_plain_number_rejects_magnitude_suffix(text):
    assert truth.parse_plain_number(text) is None


@pytest.mark.parametrize("text,expected", [("42 h", 42.0), ("1,250 units", 1250.0), ("3 min", 3.0), ("7.5%", 7.5)])
def test_parse_plain_number_keeps_units(text, expected):
    assert truth.parse_plain_number(text) == expected


def test_decimals_of():
    assert truth.decimals_of("1,250") == 0
    assert truth.decimals_of("3.25%") == 2


def test_bar_argmax_hand_computed():
    # axis range 100, guard gap 8: [30, 55, 41, 20] -> index 1 (gap 14)
    assert truth.bar_argmax([30, 55, 41, 20], 100) == 1


def test_bar_argmax_rejects_tie_and_near_tie():
    assert truth.bar_argmax([55, 55, 20], 100) is None  # exact tie
    assert truth.bar_argmax([55, 50, 20], 100) is None  # gap 5 < 8
    assert truth.bar_argmax([55, 47, 20], 100) == 0  # gap 8 == guard is accepted
    assert truth.bar_argmax([55], 100) is None


def test_bar_compare_hand_computed():
    assert truth.bar_compare(80, 40, 100) is True
    assert truth.bar_compare(40, 80, 100) is False
    assert truth.bar_compare(40, 45, 100) is None  # |gap| 5 < 8
    assert truth.bar_compare(40, 40, 100) is None


def test_line_peak_hand_computed_and_ties():
    assert truth.line_peak([10, 30, 70, 40], 100) == 2
    assert truth.line_peak([10, 70, 70, 40], 100) is None
    assert truth.line_peak([10, 70, 66, 40], 100) is None  # 4 < 8
    assert truth.line_peak([70, 10, 30, 40], 100) == 0  # first position can win


def test_table_argmax():
    assert truth.table_argmax([10.0, 40.0, 25.0]) == 1
    assert truth.table_argmax([40.0, 40.0, 25.0]) is None
    assert truth.table_argmax([100.0, 99.0, 5.0]) is None  # 1% < 2%
    assert truth.table_argmax([100.0, 90.0, 5.0]) == 0


def test_count_above_hand_computed():
    vals = [10.0, 20.0, 30.0, 40.0]
    assert truth.count_above(vals, 25.0, 1.0) == 2
    assert truth.count_above(vals, 5.0, 1.0) == 4
    assert truth.count_above(vals, 45.0, 1.0) == 0
    assert truth.count_above(vals, 30.0, 1.0) is None  # threshold on a value
    assert truth.count_above(vals, 30.5, 1.0) is None  # within margin


def test_kpi_value_reads_printed_text_not_value_field():
    k = make_kpi(value=1250.0, text="1,260")  # drawn text differs from value field
    assert truth.kpi_value(k) == 1260.0
    assert truth.kpi_value(make_kpi(text="1.2M")) is None


def test_table_cell_and_column():
    t = make_table(columns=("U", "D"), rows=("a", "b", "Total"), cells=[["10", "1.5"], ["20", "2.5"], ["30", "4.0"]],
                   total_row=True)
    assert truth.table_cell(t, 1, 0) == 20.0
    assert truth.table_cell(t, 1, 1) == 2.5
    assert truth.table_cell(t, 9, 0) is None
    assert truth.table_column(t, 0) == [10.0, 20.0]  # total row excluded
    assert truth.data_rows(t) == [0, 1]
    bad = make_table(cells=[["10", "x"], ["20", "2"], ["30", "3"]])
    assert truth.table_column(bad, 1) is None


def test_status_truths_use_drawn_state():
    p = make_status(states=("ok", "warn", "alert", "alert", "ok"))
    p.items[0].drawn_state = "alert"  # drawn differs from true state: truth follows what is drawn
    assert truth.status_count(p.items, "alert") == 3
    assert truth.status_count(p.items, "ok") == 1
    assert truth.status_count(p.items, "warn") == 1
    assert truth.status_state_of(p.items, "Press 1") == "alert"
    assert truth.status_state_of(p.items, "nope") is None


def test_status_state_of_rejects_duplicate_names():
    items = [StatusItem(name="X", value=1, threshold_warn=3, threshold_alert=5, true_state="ok", drawn_state="ok"),
             StatusItem(name="X", value=6, threshold_warn=3, threshold_alert=5, true_state="alert", drawn_state="alert")]
    assert truth.status_state_of(items, "X") is None


def test_near_tick_and_round():
    assert truth.near_tick(101, [0, 100, 200], 200) == pytest.approx(0.005)
    assert truth.round_half_up(2.5) == 3 and truth.round_half_up(1.49) == 1
