"""restyle(): the irrelevant-change twin differs only in theme (and spec_id)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import SEEDS, cached_spec, sweep  # noqa: E402

from dashguard.models import DOMAINS, THEME_NAMES, Theme  # noqa: E402
from dashguard.scenario import check_clean_invariants, restyle  # noqa: E402


def test_restyle_keeps_content_hash_except_theme():
    for s, d, c, spec in sweep(seeds=range(40)):
        for th in THEME_NAMES:
            twin = restyle(spec, th)
            norm = twin.model_copy(deep=True)
            norm.theme = spec.theme
            assert norm.pixel_hash() == spec.pixel_hash(), (s, d, c, th)
            assert twin.theme.name == th
            assert [w.id for w in twin.widgets] == [w.id for w in spec.widgets]
            assert [w.grid for w in twin.widgets] == [w.grid for w in spec.widgets]
            assert check_clean_invariants(twin) == []


def test_restyle_json_differs_only_in_theme_and_spec_id():
    spec = cached_spec(11, "retail", 3)
    twin = restyle(spec, "dark" if spec.theme.name != "dark" else "warm")
    a, b = spec.model_dump(mode="json"), twin.model_dump(mode="json")
    diff = {k for k in a if a[k] != b[k]}
    assert diff == {"spec_id", "theme"}


def test_restyle_spec_id_and_overrides():
    spec = cached_spec(3, "logistics", 2)
    assert restyle(spec, "contrast").spec_id == f"{spec.spec_id}-contrast"
    t = restyle(spec, "warm", font_scale=1.1, style_seed=42, new_spec_id="custom")
    assert t.spec_id == "custom"
    assert t.theme == Theme(name="warm", font_scale=1.1, style_seed=42)
    t2 = restyle(spec, "warm")
    assert t2.theme.font_scale == spec.theme.font_scale  # unchanged unless asked
    assert restyle(spec, "warm").theme == t2.theme  # deterministic default style_seed


def test_restyle_does_not_touch_the_original_and_is_a_deep_copy():
    spec = cached_spec(8, "manufacturing", 3)
    before = spec.model_dump_json()
    twin = restyle(spec, "dark")
    twin.widgets[0].title = "changed"
    twin.widgets[0].ext["x"] = 1
    assert spec.model_dump_json() == before
    assert spec.widgets[0].title != "changed" and "x" not in spec.widgets[0].ext


def test_restyle_can_change_default_style_seed_per_theme():
    spec = cached_spec(2, "retail", 1)
    seeds = {restyle(spec, th).theme.style_seed for th in THEME_NAMES}
    assert len(seeds) >= 3


def test_restyle_invalid_theme():
    with pytest.raises(ValueError):
        restyle(cached_spec(1, DOMAINS[0], 1), "neon")


def test_restyle_keeps_ext_and_redundancy_groups():
    for s in list(SEEDS)[:20]:
        spec = cached_spec(s, "retail", 2)
        twin = restyle(spec, "contrast")
        assert [w.ext for w in twin.widgets] == [w.ext for w in spec.widgets]
        assert twin.redundancy_groups == spec.redundancy_groups
