"""Sweep tests for dashguard.scenario.generate_spec (offline, fast)."""
from __future__ import annotations

import re
import statistics
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import COMPLEXITIES, SEEDS, cached_spec, sweep, widgets_of  # noqa: E402

from dashguard.models import (  # noqa: E402
    DOMAINS, THEME_NAMES, DashboardSpec, apply_rep, derive_state, fmt_number, rep_text,
)
from dashguard.scenario import check_clean_invariants, generate_spec  # noqa: E402
from dashguard.scenario.catalogue import CATALOGUE  # noqa: E402


def test_sweep_invariants_hold():
    bad = {(s, d, c): v for s, d, c, spec in sweep() if (v := check_clean_invariants(spec))}
    assert not bad, f"{len(bad)} specs violate invariants, e.g. {list(bad.items())[:2]}"


def test_json_roundtrip_sweep():
    for s, d, c, spec in sweep():
        again = DashboardSpec.model_validate_json(spec.model_dump_json())
        assert again == spec, (s, d, c)
        assert again.pixel_hash() == spec.pixel_hash()
        assert check_clean_invariants(again) == []


def test_determinism_same_args_identical_json():
    for c in COMPLEXITIES:
        for d in DOMAINS:
            for s in range(0, 100):
                a = generate_spec(s, d, c, "dark").model_dump_json()
                assert a == generate_spec(s, d, c, "dark").model_dump_json(), (s, d, c)
                assert cached_spec(s, d, c).model_dump_json() == generate_spec(s, d, c).model_dump_json()


def test_different_seeds_differ():
    hashes = {cached_spec(s, "manufacturing", 2).pixel_hash() for s in SEEDS}
    assert len(hashes) == len(SEEDS)


def test_content_independent_of_theme():
    for s in range(30):
        base = generate_spec(s, "retail", 3, "light")
        for th in THEME_NAMES:
            other = generate_spec(s, "retail", 3, th)
            assert other.theme.name == th
            norm = other.model_copy(deep=True)
            norm.theme = base.theme
            assert norm.pixel_hash() == base.pixel_hash(), (s, th)


def test_domain_and_theme_none_are_seeded_and_cover_all():
    domains, themes = set(), set()
    for s in range(120):
        spec = generate_spec(s, None, 2, None)
        assert spec.model_dump_json() == generate_spec(s, None, 2, None).model_dump_json()
        domains.add(spec.domain)
        themes.add(spec.theme.name)
        assert spec.model_dump_json() == generate_spec(s, spec.domain, 2, spec.theme.name).model_dump_json()
    assert domains == set(DOMAINS) and themes == set(THEME_NAMES)


def test_invalid_arguments():
    with pytest.raises(ValueError):
        generate_spec(1, "banking", 2)
    with pytest.raises(ValueError):
        generate_spec(1, "retail", 4)
    with pytest.raises(ValueError):
        generate_spec(1, "retail", 2, "neon")


def test_spec_id_and_domain():
    spec = generate_spec(77, "logistics", 1)
    assert spec.spec_id == "d77" and spec.seed == 77 and spec.domain == "logistics"
    assert [w.id for w in spec.widgets] == [f"w{i}" for i in range(1, len(spec.widgets) + 1)]


def test_sizes_per_complexity():
    ranges = {1: (3, 4), 2: (5, 6), 3: (7, 8)}
    for s, d, c, spec in sweep():
        lo, hi = ranges[c]
        assert lo <= len(spec.widgets) <= hi, (s, d, c, len(spec.widgets))
        assert spec.grid_rows in (2, 3) and spec.grid_cols in (3, 4)
        for b in widgets_of(spec, "bar"):
            assert 4 <= len(b.categories) <= 8
        for ln in widgets_of(spec, "line"):
            assert 2 <= len(ln.series) <= 4 and 6 <= len(ln.x_labels) <= 12
        for t in widgets_of(spec, "table"):
            assert 3 <= len(t.row_labels) - 1 <= 6 and 2 <= len(t.columns) <= 4
        for st in widgets_of(spec, "status"):
            assert 3 <= len(st.items) <= 6
    assert {len(cached_spec(s, "retail", 3).widgets) for s in SEEDS} == {7, 8}


def test_complexity_scales_density():
    for d in DOMAINS:
        means = [statistics.mean(len(cached_spec(s, d, c).widgets) for s in SEEDS) for c in COMPLEXITIES]
        assert means[0] < means[1] < means[2]


def test_coverage_at_complexity_2_and_3():
    for s, d, c, spec in sweep(complexities=(2, 3)):
        kinds = [w.kind for w in spec.widgets]
        assert "bar" in kinds and "table" in kinds and "status" in kinds, (s, d, c)
        assert any(len(ln.series) >= 2 for ln in widgets_of(spec, "line")), (s, d, c)
        assert spec.redundancy_groups
        assert any(w.ext.get("content_also_in") for w in spec.widgets if w.kind in ("bar", "line", "table"))
        assert "kpi" in kinds


def test_complexity_1_basics():
    for s, d, c, spec in sweep(complexities=(1,)):
        kinds = {w.kind for w in spec.widgets}
        assert {"kpi", "bar", "table"} <= kinds
        assert len(spec.redundancy_groups) == 1
        assert any(w.ext.get("content_also_in") for w in spec.widgets if w.kind in ("bar", "table"))


def test_redundancy_group_structure():
    for s, d, c, spec in sweep():
        assert 1 <= len(spec.redundancy_groups) <= (1 if c == 1 else 2)
        if c == 3:
            assert len(spec.redundancy_groups) == 2
        for g in spec.redundancy_groups:
            assert len(g.reps) == 3 and len({r.widget_id for r in g.reps}) == 3
            slots = sorted(r.slot.split(":")[0] for r in g.reps)
            assert slots == ["chart.annotation", "kpi.value", "table.cell"]
            for r in g.reps:
                assert r.value == spec.metric(g.metric_id).value


def test_group_text_is_what_apply_rep_would_write():
    """Re-applying a rep with its own value must be a no-op (faults write identical text)."""
    for s, d, c, spec in sweep(seeds=range(40)):
        twin = spec.model_copy(deep=True)
        for g in twin.redundancy_groups:
            for r in g.reps:
                apply_rep(twin, r, r.value)
                assert rep_text(r)
        assert twin.pixel_hash() == spec.pixel_hash()


def test_example_pattern_total_in_three_places():
    spec = cached_spec(5, "manufacturing", 2)
    g = spec.redundancy_groups[0]
    texts = set()
    for r in g.reps:
        w = spec.widget(r.widget_id)
        if r.slot == "kpi.value":
            texts.add(w.printed_text)
        elif r.slot.startswith("table.cell"):
            _, rr, cc = r.slot.split(":")
            texts.add(w.cells[int(rr)][int(cc)])
        else:
            assert re.fullmatch(r"(Period total|Total): [\d,]+ \S+", w.annotation_text)
            texts.add(re.search(r"[\d,]+", w.annotation_text).group())
    assert texts == {fmt_number(g.reps[0].value, 0)}


def test_totals_are_real_sums():
    for s, d, c, spec in sweep(seeds=range(60)):
        for b in widgets_of(spec, "bar"):
            if b.annotation_text:
                assert int(re.search(r"[\d,]+", b.annotation_text).group().replace(",", "")) == sum(b.drawn_values)
        for ln in widgets_of(spec, "line"):
            if ln.annotation_text:
                tot = sum(sum(x.drawn_values) for x in ln.series)
                assert int(re.search(r"[\d,]+", ln.annotation_text).group().replace(",", "")) == tot
        for t in widgets_of(spec, "table"):
            for j in range(len(t.columns)):
                kind = t.ext["col_agg"][j]
                if kind == "sum":
                    assert sum(t.cell_values[r][j] for r in range(len(t.row_labels) - 1)) == t.cell_values[-1][j]


def test_content_also_in_references_real_widgets():
    for s, d, c, spec in sweep(seeds=range(80)):
        ids = {w.id for w in spec.widgets}
        for w in spec.widgets:
            if w.kind in ("bar", "line", "table"):
                also = w.ext["content_also_in"]
                assert isinstance(also, list) and set(also) <= ids and w.id not in also
                assert also, f"{w.id} has no other widget showing its content"


def test_line_charts():
    for s, d, c, spec in sweep(complexities=(2, 3)):
        for ln in widgets_of(spec, "line"):
            keys = [x.color_key for x in ln.series]
            assert len(set(keys)) == len(keys) and set(keys) <= {"s1", "s2", "s3", "s4"}
            assert ln.end_labels is True
            assert [(e.name, e.color_key) for e in ln.legend] == [(x.name, x.color_key) for x in ln.series]
            for x in ln.series:
                assert len(x.drawn_values) == len(ln.x_labels)
                assert min(x.drawn_values) > 0
                # not a flat line: some visible movement (trend + seasonality + noise)
                assert np.std(x.drawn_values) / np.mean(x.drawn_values) > 0.02


def test_line_peaks_are_unambiguous():
    bad = 0
    for s, d, c, spec in sweep(complexities=(2, 3)):
        for ln in widgets_of(spec, "line"):
            flat = sorted((v for x in ln.series for v in x.drawn_values), reverse=True)
            bad += flat[0] == flat[1]
    assert bad == 0


def test_status_panels():
    states_seen = set()
    for s, d, c, spec in sweep():
        for st in widgets_of(spec, "status"):
            states = {i.true_state for i in st.items}
            states_seen |= states
            assert len(states) >= 2 and states != {"ok"}
            for i in st.items:
                assert i.true_state == i.drawn_state == derive_state(i)
                assert i.value not in (i.threshold_warn, i.threshold_alert)
            for word in ("green", "amber", "red", "OK", "WARN", "ALERT"):
                assert word in st.rule_text
    assert states_seen == {"ok", "warn", "alert"}


def test_bar_charts():
    for s, d, c, spec in sweep():
        for b in widgets_of(spec, "bar"):
            assert b.show_value_labels is True
            assert b.printed_labels == [fmt_number(v, b.label_decimals) for v in b.drawn_values]
            assert len(b.y_ticks) >= 3 and b.y_ticks[0] == 0
            assert b.y_max >= 1.1 * max(b.drawn_values) * (1 - 1e-12)
            assert b.y_max <= 2.6 * max(b.drawn_values)  # headroom stays modest
            assert len(set(b.drawn_values)) == len(b.drawn_values)


def test_nice_axis_values():
    for s, d, c, spec in sweep(seeds=range(60)):
        for w in spec.widgets:
            if w.kind in ("bar", "line"):
                step = w.y_ticks[1] - w.y_ticks[0]
                mant = step / 10 ** np.floor(np.log10(step))
                assert round(float(mant), 6) in (1.0, 2.0, 5.0), w.y_ticks
                assert w.y_ticks[-1] == w.y_max


def test_titles_unique_and_short():
    for s, d, c, spec in sweep():
        titles = [w.title for w in spec.widgets]
        assert len(set(titles)) == len(titles)
        assert all(1 <= len(t) <= 36 for t in titles)


def test_layouts_tile_grid_without_overlap():
    for s, d, c, spec in sweep(seeds=range(80)):
        cells = [(r, cc) for w in spec.widgets
                 for r in range(w.grid.row, w.grid.row + w.grid.row_span)
                 for cc in range(w.grid.col, w.grid.col + w.grid.col_span)]
        assert len(cells) == len(set(cells)) == spec.grid_rows * spec.grid_cols  # full tiling


def test_diversity_across_seeds():
    for c in COMPLEXITIES:
        layouts = {(cached_spec(s, "manufacturing", c).grid_rows, cached_spec(s, "manufacturing", c).grid_cols,
                    tuple((w.kind, w.grid.row, w.grid.col, w.grid.row_span, w.grid.col_span)
                          for w in cached_spec(s, "manufacturing", c).widgets)) for s in SEEDS}
        assert len(layouts) >= (12 if c == 1 else 60), (c, len(layouts))
    all_specs = [spec for *_, spec in sweep()]
    titles = {w.title for spec in all_specs for w in spec.widgets}
    assert len(titles) >= 150
    assert len({spec.subtitle for spec in all_specs}) >= 1000
    assert len({spec.title for spec in all_specs}) >= 10
    kpi_positions = {(w.grid.row, w.grid.col) for spec in all_specs for w in spec.widgets if w.kind == "kpi"}
    assert len(kpi_positions) >= 8
    table_positions = {(w.grid.row, w.grid.col, w.grid.col_span) for spec in all_specs
                       for w in spec.widgets if w.kind == "table"}
    assert len(table_positions) >= 6
    grids = {(spec.grid_rows, spec.grid_cols) for spec in all_specs}
    assert len(grids) >= 4


def test_domain_vocabulary_and_units():
    for s, d, c, spec in sweep(seeds=range(60)):
        dom = CATALOGUE[d]
        names = {n for dim in dom.entity_dims + dom.series_dims for n in dim.names}
        for b in widgets_of(spec, "bar"):
            assert set(b.categories) <= names
        for ln in widgets_of(spec, "line"):
            assert {x.name for x in ln.series} <= names
        for t in widgets_of(spec, "table"):
            assert set(t.row_labels[:-1]) <= names and t.row_labels[-1] == "Total"
        assert any(spec.metric(g.metric_id).id in {p.a_id for p in dom.pairs} | {p.b_id for p in dom.pairs}
                   for g in spec.redundancy_groups)
    # domains differ in vocabulary
    vocab = {d: {w.title for s in range(40) for w in cached_spec(s, d, 3).widgets} for d in DOMAINS}
    for a, b in (("manufacturing", "retail"), ("retail", "logistics"), ("manufacturing", "logistics")):
        assert len(vocab[a] & vocab[b]) < 3, (a, b, vocab[a] & vocab[b])


def test_value_ranges_plausible():
    skews = []
    for s, d, c, spec in sweep():
        for m in spec.metrics:
            assert np.isfinite(m.value) and m.value > 0
        for w in spec.widgets:
            if w.kind == "kpi":
                assert 0 < w.value < 5_000_000
                assert len(w.printed_text) <= 9
            if w.kind == "bar":
                assert min(w.drawn_values) >= 1
                skews.append(max(w.drawn_values) / min(w.drawn_values))
            if w.kind == "table":
                for j, col in enumerate(w.columns):
                    if "(%)" in col:
                        assert all(0 < v < 40 for v in (r[j] for r in w.cell_values))
                    assert len(col) <= 20
                assert all(len(c) <= 9 for row in w.cells for c in row)
            if w.kind == "line":
                assert all(len(lbl) <= 6 for lbl in w.x_labels)
            if w.kind == "status":
                assert all(0 < i.value < 100 for i in w.items)
        assert len(spec.title) <= 40 and len(spec.subtitle) <= 70
    assert statistics.median(skews) > 1.5 and max(skews) < 60  # skewed, not uniform and not degenerate


def test_subtitle_uses_seed_derived_dates():
    spec = generate_spec(3, "retail", 2)
    assert re.search(r"Updated \d{2} [A-Z][a-z]{2} 20\d{2} \d{2}:\d{2}$", spec.subtitle)
    assert generate_spec(3, "retail", 2).subtitle == spec.subtitle


def test_bars_use_distinct_series_colours_not_status_words():
    for s, d, c, spec in sweep(seeds=range(30)):
        for b in widgets_of(spec, "bar"):
            assert b.color_key in {"s1", "s2", "s3", "s4"}
