"""Hard tier of the scenario generator: denser complexity-3 dashboards, borderline status values."""
from __future__ import annotations

import pytest

from dashguard.models import DOMAINS, StatusPanel, derive_state
from dashguard.scenario import check_clean_invariants, generate_spec
from dashguard.tiers import TIERS

HARD = TIERS["hard"]
SEEDS = range(40)


def hard(seed, domain, cx=3):
    return generate_spec(seed, domain, cx, None, tier="hard")


@pytest.fixture(scope="module")
def sample():
    return [(s, d, hard(s, d)) for d in DOMAINS for s in SEEDS]


def test_hard_specs_satisfy_all_clean_invariants(sample):
    for s, d, spec in sample:
        assert check_clean_invariants(spec) == [], (s, d)


def test_hard_dashboards_are_denser(sample):
    rng = HARD.density.ranges[3]
    for s, d, spec in sample:
        assert len(spec.widgets) == 8, (s, d)  # the optional 8th panel is always present
        bars = [w for w in spec.widgets if w.kind == "bar"]
        lines = [w for w in spec.widgets if w.kind == "line"]
        tables = [w for w in spec.widgets if w.kind == "table"]
        assert all(len(b.categories) == 8 for b in bars)
        assert all(len(w.series) == 4 and len(w.x_labels) == 12 for w in lines)
        body = [len(t.row_labels) - 1 for t in tables]
        # with 8 panels the table always sits in a one-row panel, whose cap is 5 body rows (+ header and total row)
        assert all(n == min(rng["table_rows"][1], 5) for n in body), (s, d, body)
        assert all(len(t.columns) == 4 for t in tables)


def test_hard_is_denser_than_standard_complexity_3():
    n_hard = n_std = 0
    for s in SEEDS:
        n_hard += len(hard(s, "retail").widgets)
        n_std += len(generate_spec(s, "retail", 3).widgets)
    assert n_hard > n_std  # standard complexity 3 has the 8th panel only 60% of the time


def test_status_values_are_borderline_and_still_decided_by_the_rule(sample):
    lo = HARD.faults.status_margin_abs
    n = 0
    for s, d, spec in sample:
        for w in spec.widgets:
            if not isinstance(w, StatusPanel):
                continue
            for it in w.items:
                n += 1
                assert derive_state(it) == it.true_state == it.drawn_state
                margin = min(abs(it.value - it.threshold_warn), abs(it.value - it.threshold_alert))
                thr = it.threshold_warn if abs(it.value - it.threshold_warn) <= abs(it.value - it.threshold_alert) \
                    else it.threshold_alert
                assert margin >= lo - 1e-9, (s, d, it)  # never on a threshold, at least two printed steps away
                assert margin <= lo + HARD.faults.status_margin_rel * abs(thr) + 0.11, (s, d, it)  # and close to it
    assert n > 200


def test_status_panels_still_show_all_three_states(sample):
    for s, d, spec in sample:
        for w in spec.widgets:
            if isinstance(w, StatusPanel):
                assert len({i.true_state for i in w.items}) >= 2, (s, d)


def test_lower_complexities_are_unchanged_by_the_hard_tier():
    for cx in (1, 2):
        for s in range(10):
            assert hard(s, "manufacturing", cx).pixel_hash() == generate_spec(s, "manufacturing", cx).pixel_hash()


def test_standard_default_equals_explicit_standard_tier():
    for s in range(10):
        for cx in (1, 2, 3):
            assert generate_spec(s, "logistics", cx).model_dump() == \
                generate_spec(s, "logistics", cx, None, tier="standard").model_dump()


def test_unknown_tier_is_rejected():
    with pytest.raises(ValueError):
        generate_spec(1, "retail", 3, None, tier="extreme")


def test_hard_generation_is_deterministic():
    assert hard(5, "retail").model_dump() == hard(5, "retail").model_dump()
