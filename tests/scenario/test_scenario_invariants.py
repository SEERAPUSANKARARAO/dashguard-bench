"""check_clean_invariants must flag every kind of corruption of a clean spec."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import cached_spec, widgets_of  # noqa: E402

from dashguard.models import (  # noqa: E402
    DashboardSpec, LegendEntry, Representation, apply_rep,
)
from dashguard.scenario import check_clean_invariants  # noqa: E402


def fresh(seed: int = 5, domain: str = "manufacturing", complexity: int = 3) -> DashboardSpec:
    return cached_spec(seed, domain, complexity).model_copy(deep=True)


def first(spec, kind):
    return widgets_of(spec, kind)[0]


def annotated_bar(spec):
    return next(b for b in widgets_of(spec, "bar") if b.annotation_text)


def table_with_ratio(spec):
    return next(t for t in widgets_of(spec, "table") if any(a.startswith("ratio") for a in t.ext["col_agg"]))


def m_dup_title(s):
    s.widgets[1].title = s.widgets[0].title


def m_long_title(s):
    s.widgets[0].title = "x" * 37


def m_overlap(s):
    s.widgets[1].grid.row, s.widgets[1].grid.col = s.widgets[0].grid.row, s.widgets[0].grid.col


def m_outside(s):
    s.widgets[0].grid.col = s.grid_cols


def m_dup_id(s):
    s.widgets[1].id = s.widgets[0].id


def m_blank(s):
    first(s, "bar").blank = True


def m_kpi_text(s):
    s.widget(s.redundancy_groups[0].reps[0].widget_id).__class__  # touch
    rep = next(r for r in s.redundancy_groups[0].reps if r.slot == "kpi.value")
    s.widget(rep.widget_id).printed_text = "999"


def m_table_cell(s):
    rep = next(r for r in s.redundancy_groups[0].reps if r.slot.startswith("table.cell"))
    _, r, c = rep.slot.split(":")
    s.widget(rep.widget_id).cells[int(r)][int(c)] = "1"


def m_annotation(s):
    rep = next(r for r in s.redundancy_groups[0].reps if r.slot == "chart.annotation")
    s.widget(rep.widget_id).annotation_text = "Total: 1 units"


def m_rep_value(s):
    s.redundancy_groups[0].reps[0].value += 5


def m_apply_rep_fault(s):  # exactly what a value_mismatch fault does: not clean any more
    g = s.redundancy_groups[0]
    apply_rep(s, g.reps[1], g.reps[1].value * 1.2)


def m_two_reps(s):
    s.redundancy_groups[0].reps.pop()


def m_same_widget(s):
    g = s.redundancy_groups[0]
    g.reps[1] = Representation(widget_id=g.reps[0].widget_id, slot=g.reps[1].slot, value=g.reps[1].value,
                               text_template=g.reps[1].text_template, decimals=g.reps[1].decimals)


def m_no_groups(s):
    s.redundancy_groups = []


def m_unknown_metric(s):
    s.redundancy_groups[0].metric_id = "nope"


def m_bar_label(s):
    b = first(s, "bar")
    b.printed_labels[0] = "1"


def m_bar_len(s):
    first(s, "bar").printed_labels.pop()


def m_bar_ymax(s):
    b = first(s, "bar")
    b.y_max = max(b.drawn_values) * 0.9


def m_bar_ticks(s):
    first(s, "bar").y_ticks = [0.0, first(s, "bar").y_max]


def m_bar_value_sum(s):
    b = annotated_bar(s)
    b.drawn_values[0] += 1
    b.printed_labels[0] = f"{b.drawn_values[0]:,.0f}"


def m_bar_dup_cat(s):
    b = first(s, "bar")
    b.categories[1] = b.categories[0]


def m_legend_swap(s):
    ln = first(s, "line")
    a, b = ln.legend[0], ln.legend[1]
    ln.legend[0], ln.legend[1] = LegendEntry(name=a.name, color_key=b.color_key), LegendEntry(
        name=b.name, color_key=a.color_key)


def m_legend_missing(s):
    first(s, "line").legend.pop()


def m_end_labels(s):
    first(s, "line").end_labels = False


def m_one_series(s):
    ln = first(s, "line")
    ln.series, ln.legend = ln.series[:1], ln.legend[:1]


def m_same_colour(s):
    ln = first(s, "line")
    ln.series[1].color_key = ln.series[0].color_key
    ln.legend[1].color_key = ln.legend[0].color_key


def m_series_len(s):
    first(s, "line").series[0].drawn_values.pop()


def m_line_ymax(s):
    ln = first(s, "line")
    ln.y_max = max(max(x.drawn_values) for x in ln.series) - 1


def m_line_sum(s):
    first(s, "line").series[0].drawn_values[0] += 3


def m_status_drawn(s):
    it = first(s, "status").items[0]
    it.drawn_state = "ok" if it.true_state != "ok" else "alert"


def m_status_true(s):
    it = first(s, "status").items[0]
    it.true_state = "ok" if it.true_state != "ok" else "alert"


def m_status_all_ok(s):
    for it in first(s, "status").items:
        it.value = it.threshold_warn - 1 if it.higher_is_worse else it.threshold_warn + 1
        it.true_state = it.drawn_state = "ok"


def m_status_rule(s):
    first(s, "status").rule_text = "OK < 3% | WARN 3-5% | ALERT > 5%"


def m_status_count(s):
    st = first(s, "status")
    st.items = st.items[:2]


def m_status_on_threshold(s):
    it = first(s, "status").items[0]
    it.value = it.threshold_warn


def m_table_total(s):
    t = first(s, "table")
    t.cell_values[-1][0] += 1
    t.cells[-1][0] = f"{t.cell_values[-1][0]:,.0f}"


def m_table_text_value(s):
    t = first(s, "table")
    t.cells[0][0] = "123"
    t.cell_values[0][0] = 124.0


def m_table_ragged(s):
    first(s, "table").cells[0].pop()


def m_table_ratio(s):
    t = table_with_ratio(s)
    j = next(i for i, a in enumerate(t.ext["col_agg"]) if a.startswith("ratio"))
    t.cell_values[0][j] += 1.0
    t.cells[0][j] = f"{t.cell_values[0][j]:,.1f}"


def m_also_in_missing(s):
    b = annotated_bar(s)
    b.ext["content_also_in"] = []


def m_also_in_unknown(s):
    first(s, "table").ext["content_also_in"] = ["w99"]


def m_kpi_metric(s):
    first(s, "kpi").metric_id = "ghost"


def m_widget_count(s):
    s.widgets = s.widgets[:2]


CASES = [
    (m_dup_title, "duplicate panel title"), (m_long_title, "title must be"), (m_overlap, "overlaps"),
    (m_outside, "outside"), (m_dup_id, "duplicate widget ids"), (m_blank, "blank"),
    (m_kpi_text, "printed_text"), (m_table_cell, "cell text"), (m_annotation, "annotation"),
    (m_rep_value, "rep.value"), (m_apply_rep_fault, "metric value"), (m_two_reps, "exactly 3 reps"),
    (m_same_widget, "different widgets"), (m_no_groups, "no redundancy group"),
    (m_unknown_metric, "not in spec.metrics"), (m_bar_label, "printed label"), (m_bar_len, "differ"),
    (m_bar_ymax, "y_max"), (m_bar_ticks, "y_ticks"), (m_bar_value_sum, "sum"),
    (m_bar_dup_cat, "duplicate category"), (m_legend_swap, "legend"), (m_legend_missing, "legend"),
    (m_end_labels, "end_labels"), (m_one_series, "at least 2 series"), (m_same_colour, "color_keys"),
    (m_series_len, "x labels"), (m_line_ymax, "y_max"), (m_line_sum, "sum"), (m_status_drawn, "drawn_state"),
    (m_status_true, "true_state"), (m_status_all_ok, "mix"), (m_status_rule, "rule_text"),
    (m_status_count, "3..6 items"), (m_status_on_threshold, "threshold"), (m_table_total, "total of column"),
    (m_table_text_value, "formatted value"), (m_table_ragged, "ragged"), (m_table_ratio, "ratio column"),
    (m_also_in_missing, "content_also_in"), (m_also_in_unknown, "content_also_in"),
    (m_kpi_metric, "not in spec.metrics"), (m_widget_count, "widgets"),
]


@pytest.mark.parametrize("mutate,needle", CASES, ids=[m.__name__ for m, _ in CASES])
def test_invariant_catches_corruption(mutate, needle):
    spec = fresh()
    assert check_clean_invariants(spec) == []
    mutate(spec)
    violations = check_clean_invariants(spec)
    assert violations, f"{mutate.__name__} went undetected"
    assert any(needle in v for v in violations), (needle, violations)


def test_clean_spec_has_no_violations_and_violations_are_strings():
    assert check_clean_invariants(fresh()) == []
    spec = fresh()
    m_bar_label(spec)
    assert all(isinstance(v, str) and v for v in check_clean_invariants(spec))


def test_invariants_do_not_raise_on_malformed_widgets():
    spec = fresh()
    first(spec, "table").cell_values.pop()
    first(spec, "bar").drawn_values.append(1.0)
    assert check_clean_invariants(spec)
