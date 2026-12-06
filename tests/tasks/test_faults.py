"""Fault injection: exact diffs, thresholds, applicability, determinism."""
from __future__ import annotations

import numpy as np
import pytest

from dashguard.faults import FaultNotApplicable, applicable, inject_fault
from dashguard.faults.value_mismatch import corrupt_value
from dashguard.models import (
    FAULT_WIDGET_KINDS,
    BarChart,
    DashboardSpec,
    FaultRecord,
    FaultType,
    LineChart,
    StatusPanel,
    TableWidget,
    fmt_number,
)

from .fixtures import clean_problems, make_bar, make_line, make_spec, make_spec_of, make_status, spec_diff

FAULTS = [f for f in FaultType if f is not FaultType.NONE]
SEEDS = range(12)


def expected_paths(spec: DashboardSpec, rec: FaultRecord) -> set[str]:
    """The only JSON paths a fault of this record is allowed to change."""
    d, wi = rec.details, next(i for i, w in enumerate(spec.widgets) if w.id == rec.widget_id)
    base = f"widgets[{wi}]"
    ft = rec.fault_type
    if ft is FaultType.VALUE_MISMATCH:
        rep = f"redundancy_groups[{d['group_index']}].reps[{d['rep_index']}].value"
        slot = d["slot"]
        if slot == "kpi.value":
            return {rep, f"{base}.printed_text", f"{base}.value"}
        if slot == "chart.annotation":
            return {rep, f"{base}.annotation_text"}
        _, r, c = slot.split(":")
        return {rep, f"{base}.cells[{r}][{c}]", f"{base}.cell_values[{r}][{c}]"}
    if ft is FaultType.LABEL_GEOMETRY_MISMATCH:
        key = "drawn_values" if d["changed"] == "geometry" else "printed_labels"
        return {f"{base}.{key}[{d['index']}]"}
    if ft is FaultType.BLANK_PANEL:
        return {f"{base}.blank"}
    if ft is FaultType.STATUS_THRESHOLD_MISMATCH:
        j = next(i for i, it in enumerate(spec.widgets[wi].items) if it.name == d["item"])
        return {f"{base}.items[{j}].drawn_state"}
    if ft is FaultType.LEGEND_SWAP:
        idx = [i for i, e in enumerate(spec.widgets[wi].legend) if e.name in d["swapped_names"]]
        return {f"{base}.legend[{i}].color_key" for i in idx}
    raise AssertionError(ft)


def all_cases():
    return [(s, c, f) for s in SEEDS for c in (1, 2, 3) for f in FAULTS]


# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("ft", FAULTS)
def test_only_the_declared_slots_change(ft):
    n = 0
    for seed, cx, _ in [x for x in all_cases() if x[2] is ft]:
        spec = make_spec(seed, cx)
        if not applicable(spec, ft):
            continue
        faulty, rec = inject_fault(spec, ft, seed * 13 + 1)
        assert spec_diff(spec, faulty) == expected_paths(spec, rec), (seed, cx, rec.details)
        assert faulty.spec_id == f"{spec.spec_id}-{ft.value}"
        assert rec.fault_type is ft and rec.seed == seed * 13 + 1
        assert 0.0 <= rec.magnitude <= 1.0
        assert rec.widget_title == faulty.widget(rec.widget_id).title
        assert FaultRecord.model_validate(rec.model_dump()) == rec
        DashboardSpec.model_validate(faulty.model_dump())  # still schema-valid
        n += 1
    assert n >= 12


def test_inject_does_not_mutate_input():
    spec = make_spec(2, 3)
    before = spec.model_dump_json()
    for ft in FAULTS:
        inject_fault(spec, ft, 1)
    assert spec.model_dump_json() == before


def test_clean_fixtures_are_clean():
    for s in range(6):
        for c in (1, 2, 3):
            assert clean_problems(make_spec(s, c)) == []


def test_applicable_is_exact():
    """applicable() True <=> inject succeeds (for several seeds); False <=> FaultNotApplicable."""
    for seed, cx, ft in all_cases():
        spec = make_spec(seed, cx)
        if applicable(spec, ft):
            for s in range(3):
                inject_fault(spec, ft, s)
        else:
            with pytest.raises(FaultNotApplicable):
                inject_fault(spec, ft, 0)


def test_applicability_by_complexity_on_fixtures():
    c1, c2 = make_spec(0, 1), make_spec(0, 2)
    assert applicable(c1, FaultType.VALUE_MISMATCH) and applicable(c1, FaultType.BLANK_PANEL)
    assert applicable(c1, FaultType.LABEL_GEOMETRY_MISMATCH)
    assert not applicable(c1, FaultType.STATUS_THRESHOLD_MISMATCH)
    assert not applicable(c1, FaultType.LEGEND_SWAP)
    assert all(applicable(c2, ft) for ft in FAULTS)


def test_none_returns_identical_copy():
    spec = make_spec(1, 2)
    out, rec = inject_fault(spec, FaultType.NONE, 5)
    assert out is not spec and out == spec and out.spec_id == spec.spec_id
    assert rec.fault_type is FaultType.NONE and rec.widget_id is None
    assert applicable(spec, FaultType.NONE)


def test_determinism():
    spec = make_spec(4, 3)
    for ft in FAULTS:
        a, ra = inject_fault(spec, ft, 99)
        b, rb = inject_fault(spec, ft, 99)
        assert a.model_dump_json() == b.model_dump_json() and ra.model_dump_json() == rb.model_dump_json()
    # different seeds give variety
    outs = {inject_fault(spec, FaultType.VALUE_MISMATCH, s)[1].details["shown_value"] for s in range(20)}
    assert len(outs) > 5


def test_faults_hit_declared_widget_kinds():
    for seed, cx, ft in all_cases():
        spec = make_spec(seed, cx)
        if applicable(spec, ft):
            _, rec = inject_fault(spec, ft, seed)
            assert rec.details.get("widget_kind", spec.widget(rec.widget_id).kind) in FAULT_WIDGET_KINDS[ft]


# --------------------------------------------------------------------------- #
# value_mismatch
# --------------------------------------------------------------------------- #
def test_value_mismatch_thresholds_and_evidence():
    same_digits = total = 0
    for seed in range(40):
        spec = make_spec(seed, 3)
        faulty, rec = inject_fault(spec, FaultType.VALUE_MISMATCH, seed)
        d = rec.details
        assert abs(d["shown_value"] - d["true_value"]) >= 0.08 * abs(d["true_value"])
        assert d["rel_diff"] == pytest.approx(abs(d["shown_value"] - d["true_value"]) / d["true_value"])
        assert d["shown_text"] != d["true_text"]
        assert sorted(ch for ch in d["shown_text"] if ch.isdigit()) != sorted(ch for ch in d["true_text"] if ch.isdigit())
        # two agreeing evidence widgets, exactly the other two reps; their text is untouched
        g = spec.redundancy_groups[d["group_index"]]
        assert len(rec.evidence_widget_ids) == 2 and rec.widget_id not in rec.evidence_widget_ids
        assert set(rec.evidence_widget_ids) == {r.widget_id for r in g.reps} - {rec.widget_id}
        assert d["agreeing_widget_ids"] == rec.evidence_widget_ids
        fg = faulty.redundancy_groups[d["group_index"]]
        vals = sorted(round(r.value) for r in fg.reps)
        assert vals.count(round(d["true_value"])) == 2
        total += 1
        same_digits += len(str(int(d["shown_value"]))) == len(str(int(d["true_value"])))
    assert same_digits / total >= 0.9


def test_value_mismatch_table_element_is_row_label():
    seen = False
    for seed in range(40):
        spec = make_spec(seed, 3)
        _, rec = inject_fault(spec, FaultType.VALUE_MISMATCH, seed)
        if rec.details["slot"].startswith("table.cell"):
            assert rec.element == "Total" and rec.details["column"] in ("Units", "Downtime h")
            seen = True
        else:
            assert rec.element is None
    assert seen


@pytest.mark.parametrize("true_value,decimals", [
    (0.0, 0), (0.0, 1), (1.0, 0), (2.0, 0), (9.0, 0), (3.2, 1), (0.04, 1), (12.5, 1), (100.0, 0), (1250.0, 0),
    (999999.0, 0), (0.5, 2), (7.0, 0), (45.25, 2),
])
def test_corrupt_value_always_valid(true_value, decimals):
    text_of = lambda v: fmt_number(v, decimals)  # noqa: E731
    for s in range(60):
        new = corrupt_value(true_value, decimals, text_of, np.random.default_rng(s))
        assert text_of(new) != text_of(true_value)
        if true_value:
            assert abs(new - true_value) >= 0.08 * abs(true_value) - 1e-9
        assert new >= 0


def test_value_mismatch_not_applicable_when_group_is_blank_or_inconsistent():
    spec = make_spec(0, 1)
    ref = spec.redundancy_groups[0].reps[0].widget_id
    spec.widget(ref).blank = True
    assert not applicable(spec, FaultType.VALUE_MISMATCH)
    spec = make_spec(0, 1)
    spec.redundancy_groups[0].reps[1].value += 5  # already inconsistent: not a clean group
    assert not applicable(spec, FaultType.VALUE_MISMATCH)
    spec = make_spec(0, 1)
    spec.redundancy_groups[0].reps[2].widget_id = spec.redundancy_groups[0].reps[0].widget_id  # 2 widgets only
    assert not applicable(spec, FaultType.VALUE_MISMATCH)


# --------------------------------------------------------------------------- #
# label_geometry_mismatch
# --------------------------------------------------------------------------- #
def test_label_geometry_thresholds_and_modes():
    modes = set()
    for seed in range(60):
        spec = make_spec(seed, 3)
        faulty, rec = inject_fault(spec, FaultType.LABEL_GEOMETRY_MISMATCH, seed)
        d = rec.details
        w = faulty.widget(rec.widget_id)
        assert isinstance(w, BarChart)
        i = d["index"]
        assert w.categories[i] == rec.element == d["category"]
        printed = float(w.printed_labels[i].replace(",", ""))
        drawn = w.drawn_values[i]
        gap = abs(printed - drawn) / w.y_max
        assert gap >= 0.22 and gap == pytest.approx(d["gap_frac_of_axis"])
        assert gap * 0.55 * spec.canvas.height >= 60.0  # >= 60 px at render size
        assert max(w.drawn_values) <= w.y_max and min(w.drawn_values) >= 0  # y_max stays valid
        assert printed <= w.y_max and printed >= 0
        modes.add(d["changed"])
        assert 0 < rec.magnitude <= 1
        # untouched: other bars, annotation, table
        assert w.annotation_text == spec.widget(rec.widget_id).annotation_text
    # generated bar charts carry an annotation total / duplicate content, so a changed LABEL would be
    # text-detectable (labels no longer sum to the total): only the geometry variant is allowed there
    assert modes == {"geometry"}


def test_label_variant_only_when_no_text_cue_exists():
    modes = set()
    for seed in range(40):
        spec = make_spec_of([make_bar()])
        w0 = spec.widgets[0]
        w0.annotation_text = None
        w0.ext.pop("content_also_in", None)
        _, rec = inject_fault(spec, FaultType.LABEL_GEOMETRY_MISMATCH, seed)
        modes.add(rec.details["changed"])
        assert rec.details["text_detectable"] is False
    assert modes == {"geometry", "label"}


def test_label_geometry_requires_visible_clean_labels():
    spec = make_spec_of([make_bar(labels=False)])
    assert not applicable(spec, FaultType.LABEL_GEOMETRY_MISMATCH)
    spec = make_spec_of([make_bar()])
    assert applicable(spec, FaultType.LABEL_GEOMETRY_MISMATCH)
    spec.widgets[0].blank = True
    assert not applicable(spec, FaultType.LABEL_GEOMETRY_MISMATCH)
    spec = make_spec_of([make_bar()])
    spec.widgets[0].printed_labels[0] = "999"  # already inconsistent bar is not a clean candidate
    out, rec = inject_fault(spec, FaultType.LABEL_GEOMETRY_MISMATCH, 1)
    assert rec.details["index"] != 0


def test_label_geometry_rounding_with_decimals_and_small_axis():
    for seed in range(40):
        bar = make_bar(values=(1.2, 2.4, 3.6, 3.0), y_max=4.0, decimals=1)
        spec = make_spec_of([bar])
        _, rec = inject_fault(spec, FaultType.LABEL_GEOMETRY_MISMATCH, seed)
        assert rec.details["gap_frac_of_axis"] >= 0.22


# --------------------------------------------------------------------------- #
# blank_panel
# --------------------------------------------------------------------------- #
def test_blank_panel_semantics():
    for seed in range(20):
        spec = make_spec(seed, 3)
        faulty, rec = inject_fault(spec, FaultType.BLANK_PANEL, seed)
        w = faulty.widget(rec.widget_id)
        assert w.blank and isinstance(w, (BarChart, LineChart, TableWidget))
        assert set(rec.evidence_widget_ids) == set(spec.widget(rec.widget_id).ext["content_also_in"])
        assert all(not faulty.widget(i).blank for i in rec.evidence_widget_ids)
        assert rec.details["widget_kind"] == w.kind and isinstance(rec.details["metric_ids"], list)
        if w.kind != "line":  # the fixture's line chart carries no metric hint
            assert rec.details["metric_ids"]
        assert sum(x.blank for x in faulty.widgets) == 1


def test_blank_panel_requires_existing_non_blank_evidence():
    bar = make_bar(ext={"content_also_in": ["ghost"]})
    assert not applicable(make_spec_of([bar]), FaultType.BLANK_PANEL)  # referenced widget missing
    bar = make_bar(ext={"content_also_in": []})
    assert not applicable(make_spec_of([bar]), FaultType.BLANK_PANEL)
    bar = make_bar(ext={"content_also_in": ["k1"]})
    kpi = make_spec(0, 1).widgets[0]
    kpi = kpi.model_copy(update={"id": "k1"})
    spec = make_spec_of([bar, kpi])
    assert applicable(spec, FaultType.BLANK_PANEL)
    kpi.blank = True
    assert not applicable(spec, FaultType.BLANK_PANEL)
    # a KPI or status panel is never blanked even with content_also_in
    spec = make_spec_of([make_status(wid="s1")])
    spec.widgets[0].ext["content_also_in"] = ["s1"]
    assert not applicable(spec, FaultType.BLANK_PANEL)


# --------------------------------------------------------------------------- #
# status_threshold_mismatch
# --------------------------------------------------------------------------- #
def test_status_mismatch_properties_and_extreme_share():
    n_ext = n_total = 0
    for seed in range(200):
        spec = make_spec(seed % 20, 2)
        faulty, rec = inject_fault(spec, FaultType.STATUS_THRESHOLD_MISMATCH, seed)
        d = rec.details
        panel = faulty.widget(rec.widget_id)
        assert isinstance(panel, StatusPanel)
        item = next(i for i in panel.items if i.name == rec.element)
        assert item.drawn_state == d["drawn_state"] != d["true_state"] == item.true_state
        assert [i.drawn_state != i.true_state for i in panel.items].count(True) == 1
        if d["true_state"] in ("ok", "alert"):
            n_total += 1
            n_ext += d["steps"] == 2
            assert rec.magnitude == (1.0 if d["steps"] == 2 else 0.6)
    assert 0.35 <= n_ext / n_total <= 0.65


# --------------------------------------------------------------------------- #
# legend_swap
# --------------------------------------------------------------------------- #
def test_legend_swap_properties():
    for seed in range(30):
        spec = make_spec(seed, 2)
        faulty, rec = inject_fault(spec, FaultType.LEGEND_SWAP, seed)
        w, w0 = faulty.widget(rec.widget_id), spec.widget(rec.widget_id)
        assert isinstance(w, LineChart)
        a, b = rec.details["swapped_names"]
        assert rec.element in (a, b) and a != b
        assert [s.model_dump() for s in w.series] == [s.model_dump() for s in w0.series]  # lines untouched
        la = next(e for e in w.legend if e.name == a)
        sa = next(s for s in w.series if s.name == a)
        assert la.color_key != sa.color_key  # legend now contradicts the series colour
        assert sorted(e.color_key for e in w.legend) == sorted(e.color_key for e in w0.legend)


def test_legend_swap_not_applicable_cases():
    one = make_line(series={"Only": [1, 2, 3, 4]})
    assert not applicable(make_spec_of([one]), FaultType.LEGEND_SWAP)
    same = make_line()
    for e in same.legend:
        e.color_key = "s1"
    for s in same.series:
        s.color_key = "s1"
    assert not applicable(make_spec_of([same]), FaultType.LEGEND_SWAP)  # same colours: swap is a no-op
    ok = make_line()
    assert applicable(make_spec_of([ok]), FaultType.LEGEND_SWAP)
    ok.end_labels = False
    assert not applicable(make_spec_of([ok]), FaultType.LEGEND_SWAP)  # no independent evidence
    swapped = make_line()
    swapped.legend[0].color_key, swapped.legend[1].color_key = swapped.legend[1].color_key, swapped.legend[0].color_key
    assert not applicable(make_spec_of([swapped]), FaultType.LEGEND_SWAP)  # already faulty
