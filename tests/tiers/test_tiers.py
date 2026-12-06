"""The tier table (dashguard/tiers.py): consistency with the code, the measurement error and the docs."""
from __future__ import annotations

import ast
from dataclasses import fields
from pathlib import Path

import pytest

from dashguard import tiers
from dashguard.faults import label_geometry, value_mismatch
from dashguard.tasks import truth
from dashguard.tiers import (
    HARD, MEASUREMENT_ERROR, MIN_AXIS_PX, SAFETY_FACTOR, STANDARD, TIERS, Accept, FaultKnobs, ProbeKnobs,
    accept_floors_ok, get_tier, tier_of,
)
from dashguard.validate import _probes, checks

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("name", list(TIERS))
def test_acceptance_floors_are_consistent_with_generation_and_measurement(name):
    assert accept_floors_ok(TIERS[name]) == []


def test_floors_check_detects_a_floor_below_the_measurement_error():
    import dataclasses

    t = TIERS[HARD]
    bad = dataclasses.replace(t, accept=dataclasses.replace(t.accept, min_label_gap_px=1.0, probe_min_gap_px=3.0))
    problems = accept_floors_ok(bad)
    assert any("min_label_gap_px" in p for p in problems) and any("probe_min_gap_px" in p for p in problems)


def test_hard_numbers_follow_the_documented_measurements():
    """The hard floors are >= SAFETY_FACTOR x the measured error (not tuned to make samples pass)."""
    a = TIERS[HARD].accept
    assert a.min_label_gap_px >= SAFETY_FACTOR * MEASUREMENT_ERROR["bar_px"]
    assert a.probe_min_gap_px >= SAFETY_FACTOR * 2 * MEASUREMENT_ERROR["line_px"]
    assert a.min_swatch_dist >= SAFETY_FACTOR * MEASUREMENT_ERROR["ink_rgb"]
    # half the NUMBER tolerance, on the smallest real plot, is still >= 3x the line-marker error
    assert a.geometry_agree_frac * TIERS[HARD].probes.tolerance_frac * MIN_AXIS_PX >= SAFETY_FACTOR * MEASUREMENT_ERROR["line_px"]
    # the smallest generated label gap (10% of the smallest plot) clears the pixel floor
    assert TIERS[HARD].faults.label_gap_min_frac * MIN_AXIS_PX >= a.min_label_gap_px


def test_hard_is_subtler_than_standard_but_never_looser_than_resolution():
    s, h = TIERS[STANDARD], TIERS[HARD]
    assert h.faults.value_rel_diff[1] < s.faults.value_rel_diff[0]
    assert h.faults.label_gap_max_frac is not None and h.faults.label_gap_max_frac < s.faults.label_gap_min_frac
    assert h.probes.min_gap_frac < s.probes.min_gap_frac and h.probes.tolerance_frac < s.probes.tolerance_frac
    assert h.accept.min_swatch_dist == s.accept.min_swatch_dist  # the colour floor is not relaxed
    assert h.complexities == (3,) and s.complexities == (1, 2, 3)


def test_standard_constants_of_the_modules_equal_the_table():
    s = TIERS[STANDARD]
    assert value_mismatch.MIN_REL_DIFF == s.faults.value_min_rel_diff
    assert label_geometry.MIN_GAP_FRAC == s.faults.label_gap_min_frac
    assert label_geometry.MIN_GAP_PX == s.faults.label_gap_min_px_est
    assert (truth.MIN_GAP_FRAC, truth.MIN_REL_GAP_TABLE, truth.MIN_MARGIN_FRAC, truth.TOLERANCE_FRAC) == (
        s.probes.min_gap_frac, s.probes.table_min_rel_gap, s.probes.count_margin_frac, s.probes.tolerance_frac)
    # the re-derivation modules cannot import the table (independence): their literals must equal it
    assert _probes.MIN_GAP_PX == s.accept.probe_min_gap_px
    assert _probes.MIN_REL_GAP_TABLE == s.accept.table_min_rel_gap
    assert _probes.MIN_MARGIN_FRAC_TABLE == s.accept.count_min_margin_frac
    assert _probes.GEOMETRY_AGREE_FRAC == s.accept.geometry_agree_frac
    for k in ("min_rel_diff", "min_label_gap_px", "min_label_gap_frac", "min_swatch_dist", "geometry_agree_frac",
              "min_status_margin"):
        assert checks.T[k] == getattr(s.accept, k)


def test_every_knob_is_in_the_documented_table():
    documented = {path.split(".")[-1] for _, path, _ in tiers._ROWS}
    for cls in (FaultKnobs, ProbeKnobs, Accept):
        for f in fields(cls):
            assert f.name in documented, f"{cls.__name__}.{f.name} is missing from the knob table"


def test_docs_table_is_generated_from_the_code():
    text = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    block = text.split("<!-- tier-table:start -->")[1].split("<!-- tier-table:end -->")[0].strip()
    assert block == tiers.tier_table_markdown(), "docs/ARCHITECTURE.md tier table is out of date: regenerate it"


def test_tier_lookup():
    assert get_tier(None).name == STANDARD and get_tier("hard").name == HARD
    with pytest.raises(ValueError):
        get_tier("nightmare")
    assert tier_of(None) == STANDARD and tier_of({}) == STANDARD
    assert tier_of({"tier": "hard"}) == HARD
    assert tier_of({"tier": "unknown"}) == STANDARD  # an unknown tag never relaxes anything


def test_tiers_module_is_a_leaf_so_the_validator_may_read_it():
    tree = ast.parse((ROOT / "dashguard" / "tiers.py").read_text(encoding="utf-8"))
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            assert not (n.module or "").startswith("dashguard") and n.level == 0, n.module
        if isinstance(n, ast.Import):
            assert not any(a.name.startswith("dashguard") for a in n.names)


def test_python_310_syntax_no_nested_same_quote_fstrings():
    """The Docker image (3.11) once failed on a nested same-quote f-string: parse every module of the tier work."""
    for rel in ("tiers.py", "faults/value_mismatch.py", "faults/legend_swap.py", "validate/checks.py",
                "validate/mutate.py", "scenario/generator.py", "cli.py"):
        ast.parse((ROOT / "dashguard" / rel).read_text(encoding="utf-8"), rel, feature_version=(3, 10))
