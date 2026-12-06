"""Hard tier: fault knobs, probe knobs and the task tag (one test group per knob of dashguard/tiers.py)."""
from __future__ import annotations

import math

import numpy as np
import pytest

from dashguard.faults import FaultNotApplicable, applicable, inject_fault
from dashguard.faults.legend_swap import closest_pairs, colour_distance
from dashguard.faults.value_mismatch import corrupt_value_subtle, transpositions
from dashguard.models import BarChart, FaultType, LineChart, StatusPanel, derive_state, fmt_number
from dashguard.render.palette import THEMES, hex_to_rgb
from dashguard.scenario import generate_spec
from dashguard.tasks import build_group
from dashguard.tiers import TIERS

HARD, STD = TIERS["hard"], TIERS["standard"]
DOMS = ("manufacturing", "retail", "logistics")


def hspec(seed: int, domain: str | None = None):
    return generate_spec(seed, domain or DOMS[seed % 3], 3, None, tier="hard")


SEEDS = list(range(60))


# --------------------------------------------------------------------------- value_mismatch
def test_transpositions_helper():
    assert 1248.0 in transpositions(1284.0, 0)
    assert 1824.0 in transpositions(1284.0, 0)
    assert 2184.0 in transpositions(1284.0, 0)
    assert all(v != 1284.0 for v in transpositions(1284.0, 0))
    assert 184.0 not in transpositions(1084.0, 0)  # a swap that puts a zero in front is skipped
    assert transpositions(111.0, 0) == []  # equal digits: nothing to swap
    assert set(transpositions(12.5, 1)) == {21.5, 15.2}  # decimals are handled (the point stays in place)


def test_hard_value_mismatch_is_small_and_still_identifiable():
    kinds = set()
    for seed in SEEDS:
        spec = hspec(seed)
        faulty, rec = inject_fault(spec, FaultType.VALUE_MISMATCH, seed, "hard")
        d = rec.details
        assert 0.015 <= d["rel_diff"] <= 0.06, d
        assert d["corruption"] in ("offset", "transposition")
        kinds.add(d["corruption"])
        if d["corruption"] == "offset":
            assert 0.02 - 1e-9 <= d["rel_diff"] <= 0.05 + 1e-9
        else:  # a transposition keeps the digits and changes their order
            assert sorted(c for c in d["shown_text"] if c.isdigit()) == sorted(c for c in d["true_text"] if c.isdigit())
        assert d["shown_text"] != d["true_text"]
        # two printings still agree, so the odd one is identifiable
        g = faulty.redundancy_groups[d["group_index"]]
        vals = sorted(round(r.value, 6) for r in g.reps)
        assert vals.count(round(d["true_value"], 6)) == 2 and len(g.reps) == 3
    assert kinds == {"offset", "transposition"}


def test_hard_value_corruption_function_is_deterministic_and_total():
    knobs = HARD.faults
    text_of = lambda v: fmt_number(v, 0)  # noqa: E731
    for true in (0.0, 7.0, 95.0, 1284.0, 48_302.0, 1_250_000.0):
        a = corrupt_value_subtle(true, 0, text_of, np.random.default_rng(3), knobs)
        b = corrupt_value_subtle(true, 0, text_of, np.random.default_rng(3), knobs)
        assert a == b and text_of(a[0]) != text_of(true) and a[0] >= 0


def test_standard_value_mismatch_is_unchanged():
    for seed in range(20):
        spec = generate_spec(seed, DOMS[seed % 3], 3)
        _, rec = inject_fault(spec, FaultType.VALUE_MISMATCH, seed)
        _, rec2 = inject_fault(spec, FaultType.VALUE_MISMATCH, seed, "standard")
        assert rec == rec2 and "corruption" not in rec.details and rec.details["rel_diff"] >= 0.08 - 1e-9


# --------------------------------------------------------------------------- label_geometry_mismatch
def test_hard_label_gap_is_in_the_10_to_14_percent_band():
    lo, hi = HARD.faults.label_gap_min_frac, HARD.faults.label_gap_max_frac
    seen = set()
    for seed in SEEDS:
        spec = hspec(seed)
        faulty, rec = inject_fault(spec, FaultType.LABEL_GEOMETRY_MISMATCH, seed, "hard")
        d = rec.details
        assert lo - 1e-9 <= d["gap_frac_of_axis"] <= hi + 1e-9, d
        w = faulty.widget(rec.widget_id)
        i = d["index"]
        # the gap really is in the spec: label text vs drawn height
        printed = float(w.printed_labels[i].replace(",", ""))
        assert abs(abs(printed - w.drawn_values[i]) / w.y_max - d["gap_frac_of_axis"]) < 1e-9
        assert 0.05 * w.y_max <= w.drawn_values[i] <= w.y_max
        seen.add(d["changed"])
    assert "geometry" in seen


def test_hard_label_gap_is_far_above_the_pixel_floor_on_the_smallest_plot():
    # 10% of the smallest real plot (169 px) is 16.9 px; the validator floor for the hard tier is 15 px
    assert HARD.faults.label_gap_min_frac * 169.0 >= HARD.accept.min_label_gap_px
    assert HARD.accept.min_label_gap_px >= 3 * 0.65


def test_standard_label_gap_is_unchanged():
    for seed in range(15):
        spec = generate_spec(seed, DOMS[seed % 3], 3)
        _, rec = inject_fault(spec, FaultType.LABEL_GEOMETRY_MISMATCH, seed)
        assert rec.details["gap_frac_of_axis"] >= 0.22 - 1e-9


def test_hard_label_geometry_not_applicable_when_no_bar_has_room():
    spec = hspec(3)
    w = next(x for x in spec.widgets if isinstance(x, BarChart))
    w.drawn_values = [w.y_max * 0.5] * len(w.drawn_values)  # fine
    w.printed_labels = [fmt_number(v, 0) for v in w.drawn_values]
    assert applicable(spec, FaultType.LABEL_GEOMETRY_MISMATCH, "hard")
    for x in spec.widgets:
        if isinstance(x, BarChart):
            x.show_value_labels = False
    assert not applicable(spec, FaultType.LABEL_GEOMETRY_MISMATCH, "hard")
    with pytest.raises(FaultNotApplicable):
        inject_fault(spec, FaultType.LABEL_GEOMETRY_MISMATCH, 1, "hard")


# --------------------------------------------------------------------------- status_threshold_mismatch
def test_hard_status_fault_sits_on_a_borderline_item_and_contradicts_the_rule():
    for seed in SEEDS:
        spec = hspec(seed)
        faulty, rec = inject_fault(spec, FaultType.STATUS_THRESHOLD_MISMATCH, seed, "hard")
        w = faulty.widget(rec.widget_id)
        assert isinstance(w, StatusPanel)
        it = next(i for i in w.items if i.name == rec.element)
        margin = min(abs(it.value - it.threshold_warn), abs(it.value - it.threshold_alert))
        assert margin >= HARD.faults.status_margin_abs - 1e-9  # borderline but never on the threshold
        assert margin <= 0.2 + 0.04 * max(it.threshold_warn, it.threshold_alert) + 0.11
        assert it.drawn_state != derive_state(it) == it.true_state  # the colour contradicts the printed rule
        assert rec.magnitude in (pytest.approx(0.6), pytest.approx(0.36))  # scaled down: harder to notice


def test_standard_status_magnitude_is_unchanged():
    spec = generate_spec(4, "retail", 3)
    mags = {inject_fault(spec, FaultType.STATUS_THRESHOLD_MISMATCH, s)[1].magnitude for s in range(20)}
    assert mags <= {1.0, 0.6}


# --------------------------------------------------------------------------- legend_swap
def _pair_dist(theme, a, b):
    return math.dist(hex_to_rgb(THEMES[theme]["series"][a]), hex_to_rgb(THEMES[theme]["series"][b]))


def test_hard_legend_swap_uses_the_closest_palette_pair():
    for seed in SEEDS:
        spec = hspec(seed)
        faulty, rec = inject_fault(spec, FaultType.LEGEND_SWAP, seed, "hard")
        cols = rec.details["series_colors"]  # name -> colour key before the swap
        assert sorted(cols.values()) == ["s1", "s4"]  # blue / cyan: the closest pair of every theme
        w = faulty.widget(rec.widget_id)
        keys = [s.color_key for s in w.series]
        best = min(_pair_dist(spec.theme.name, a, b) for i, a in enumerate(keys) for b in keys[i + 1:])
        assert abs(_pair_dist(spec.theme.name, *cols.values()) - best) < 1e-9
        assert rec.details["swatch_distance"] >= HARD.accept.min_swatch_dist  # still far from the floor
        assert rec.magnitude == 0.5


def test_closest_pairs_prefers_the_nearest_colours_when_three_series_are_present():
    spec = hspec(1)
    w = next(x for x in spec.widgets if isinstance(x, LineChart))
    w.series, w.legend = w.series[:3], w.legend[:3]
    keys = [e.color_key for e in w.legend]
    pairs = closest_pairs(spec, w)
    assert pairs
    got = {tuple(sorted((keys[a], keys[b]))) for a, b in pairs}
    best = min(colour_distance(spec.theme.name, a, b) for i, a in enumerate(keys) for b in keys[i + 1:])
    assert all(abs(colour_distance(spec.theme.name, *g) - best) < 1e-6 for g in got)


def test_standard_legend_swap_still_picks_any_pair():
    pairs = set()
    for seed in range(40):
        spec = generate_spec(seed, DOMS[seed % 3], 3)
        _, rec = inject_fault(spec, FaultType.LEGEND_SWAP, seed)
        pairs.add(tuple(sorted(rec.details["series_colors"].values())))
        assert rec.magnitude == 0.8
    assert len(pairs) > 2


# --------------------------------------------------------------------------- probes
def _group(seed, ft, tier="hard", probes=4):
    return build_group(seed, ft, DOMS[seed % 3], 3, "light", n_probes=probes, tier=tier)


def test_every_hard_task_carries_the_tier_tag_and_standard_tasks_do_not():
    for ft in (FaultType.VALUE_MISMATCH, FaultType.NONE, FaultType.STATUS_THRESHOLD_MISMATCH):
        for d in _group(5, ft):
            assert d.task.meta["tier"] == "hard"
        for d in _group(5, ft, tier="standard"):
            assert "tier" not in d.task.meta


def test_hard_probe_gaps_are_tighter_but_never_below_the_knob():
    gaps = {"hard": [], "standard": []}
    tol = {"hard": set(), "standard": set()}
    for tier in ("hard", "standard"):
        for seed in range(100, 160):
            for d in build_group(seed, FaultType.NONE, DOMS[seed % 3], 3, "light", n_probes=12, tier=tier):
                t = d.task
                if t.probe_type in ("bar_argmax", "line_peak", "bar_compare"):
                    gaps[tier].append(t.meta["gap_frac"])
                if t.probe_type == "bar_read_value":
                    w = d.spec.widget(t.meta["widget_id"])
                    tol[tier].add(round(t.answer.tolerance_abs / w.y_max, 6))
    assert min(gaps["hard"]) >= HARD.probes.min_gap_frac - 1e-9
    assert min(gaps["standard"]) >= STD.probes.min_gap_frac - 1e-9
    assert min(gaps["hard"]) < STD.probes.min_gap_frac  # the hard tier really uses the tighter range
    mean = lambda xs: sum(xs) / len(xs)  # noqa: E731
    assert mean(gaps["hard"]) < mean(gaps["standard"])
    assert tol["hard"] == {HARD.probes.tolerance_frac} and tol["standard"] == {STD.probes.tolerance_frac}


def test_hard_number_tolerance_is_recoverable_by_the_validator_pixel_floor():
    """Half the tolerance (what the validator accepts) on the smallest plot is still 3x the line-marker error."""
    assert 0.5 * HARD.probes.tolerance_frac * 169.0 >= 3 * 1.39


def test_hard_table_probes_use_the_smaller_margins():
    margins = []
    for seed in range(200, 260):
        for d in build_group(seed, FaultType.NONE, DOMS[seed % 3], 3, "dark", n_probes=12, tier="hard"):
            if d.task.probe_type == "table_argmax":
                margins.append(d.task.meta["rel_gap"])
    assert margins and min(margins) >= HARD.probes.table_min_rel_gap - 1e-9


def test_hard_difficulty_is_higher_than_standard_for_the_same_fault_types():
    def mean_diff(tier):
        ds = []
        for seed in range(300, 330):
            for ft in (FaultType.VALUE_MISMATCH, FaultType.LABEL_GEOMETRY_MISMATCH, FaultType.STATUS_THRESHOLD_MISMATCH,
                       FaultType.LEGEND_SWAP):
                for d in build_group(seed, ft, DOMS[seed % 3], 3, "light", n_probes=0, tier=tier):
                    if d.task.variant == "base":
                        ds.append(d.task.difficulty)
        return sum(ds) / len(ds)

    assert mean_diff("hard") > mean_diff("standard") + 0.5


def test_unknown_tier_is_rejected_everywhere():
    spec = generate_spec(1, "retail", 3)
    with pytest.raises(ValueError):
        applicable(spec, FaultType.VALUE_MISMATCH, "nope")
    with pytest.raises(ValueError):
        inject_fault(spec, FaultType.VALUE_MISMATCH, 1, "nope")
    with pytest.raises(ValueError):
        build_group(1, FaultType.NONE, "retail", 3, "light", tier="nope")
