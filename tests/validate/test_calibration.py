"""Calibration on freshly generated tasks: every legitimate task must pass (zero false rejections)."""
from __future__ import annotations

import pytest

from dashguard.models import DOMAINS, FaultType
from dashguard.validate import summarize_reports

from .conftest import COMPLEXITIES


def test_sample_is_large_and_diverse(sample):
    assert len(sample.items) >= 180, len(sample.items)  # 360+ with 2 seeds (the default on >= 4 cores)
    assert sample.skipped <= 2
    fams = {it[0].family for it in sample.items}
    assert fams == {"audit", "probe"}
    assert len({it[0].probe_type for it in sample.items if it[0].family == "probe"}) >= 9
    assert {it[1].theme.name for it in sample.items} == {"light", "dark", "contrast", "warm"}
    assert {it[1].domain for it in sample.items} == set(DOMAINS)
    assert {it[0].variant for it in sample.items} == {"base", "clean_twin", "restyled"}


def _why(it, r):
    return it[0].task_id, [(c.name, c.detail) for c in r.checks if not c.passed and c.severity == "error"]


def test_zero_false_rejections(sample):
    """Every rejection must be a verified real defect; anything else is a validator bug (never loosen to hide it)."""
    bad = [_why(it, r) for it, r in sample.false_rejections]
    assert bad == [], f"{len(bad)} legitimate tasks rejected, e.g. {bad[:3]}"


def test_rejections_are_rare_and_only_occluded_markers(sample):
    """The only dataset defect seen on fresh data: the decisive line marker sits under another series' marker."""
    assert len(sample.real_defects) == len(sample.rejected)
    assert len(sample.rejected) <= max(2, len(sample.items) // 100), [_why(*x)[0] for x in sample.rejected]


@pytest.mark.parametrize("domain", DOMAINS)
@pytest.mark.parametrize("cx", COMPLEXITIES)
@pytest.mark.parametrize("ft", [f.value for f in FaultType])
def test_cell_of_the_sweep_passes(sample, domain, cx, ft):
    idx = [i for i, c in enumerate(sample.cells) if c["domain"] == domain and c["cx"] == cx and c["ft"] == ft]
    assert idx, "no tasks generated for this cell (fault not applicable for every seed)" \
        if ft != "none" else "clean cell is always generated"
    bad = {id(sample.items[i]) for i, _ in [(i, 0) for i in idx]} & {id(it) for it, _ in sample.false_rejections}
    assert not bad


def test_every_check_ran_for_every_task(sample):
    names = {"spec_valid", "image_integrity", "layout_legibility", "text_layer_rederivation", "pixel_rederivation",
             "evidence_sufficiency", "answer_format", "blind_safety"}
    for r in sample.reports:
        assert names <= {c.name for c in r.checks}
        assert "validator_crash" not in {c.name for c in r.checks}


def test_summarize_reports(sample):
    s = summarize_reports(sample.reports, [it[0] for it in sample.items])
    assert s["n_tasks"] == len(sample.items) and s["n_rejected"] == len(sample.real_defects)
    assert s["pass_rate"] >= 0.99 and len(s["failed_tasks"]) == s["n_rejected"]
    assert all(v["pass_rate"] >= 0.99 for k, v in s["per_check"].items() if v["severity"] == "error")
    assert set(s["by_fault_type"]) == {f.value for f in FaultType}
    assert set(s["by_family"]) == {"audit", "probe"} and "bar_argmax" in s["by_probe_type"]
    assert sum(v["n"] for v in s["by_fault_type"].values()) == s["n_tasks"]
    # reports without tasks still give the per-check table
    assert "by_family" in summarize_reports(sample.reports[:3]) and summarize_reports([])["n_tasks"] == 0


def test_independent_visual_dependence_report(sample):
    """The visual_dependence check is a warning, never an error; most 'visual' tasks are confirmed visual."""
    n = confirmed = 0
    for it, r in zip(sample.items, sample.reports):
        if it[0].visual_dependence != "visual":
            continue
        ch = [c for c in r.checks if c.name == "visual_dependence"][0]
        assert ch.severity == "warn"
        n += 1
        confirmed += int(ch.passed)
    assert n > 50 and confirmed / n >= 0.8
