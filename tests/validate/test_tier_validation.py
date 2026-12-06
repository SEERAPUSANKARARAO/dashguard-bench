"""Tier-aware validation: the hard tier's acceptance thresholds, mis-tagging, hard-only mutants, no false rejections."""
from __future__ import annotations

import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pytest

from dashguard.models import FaultType, Task
from dashguard.tiers import TIERS
from dashguard.validate import mutate as MU
from dashguard.validate import run_mutation_suite, validate_task
from dashguard.validate.checks import T, thresholds_for

DOMS = ("manufacturing", "retail", "logistics")
CELLS = [(900_001 + 7 * k, ft, DOMS[k % 3], ["light", "dark", "contrast", "warm"][k % 4], k % 3 == 0)
         for k, ft in enumerate([FaultType.VALUE_MISMATCH, FaultType.LABEL_GEOMETRY_MISMATCH,
                                 FaultType.STATUS_THRESHOLD_MISMATCH, FaultType.LEGEND_SWAP, FaultType.BLANK_PANEL,
                                 FaultType.NONE] * 3)] + [
    (901_001 + 11 * k, FaultType.LABEL_GEOMETRY_MISMATCH, DOMS[k % 3], ["warm", "light", "dark"][k % 3], False)
    for k in range(4)]


def _work(args):
    from dashguard.render import render_dashboard
    from dashguard.tasks import build_group

    (seed, ft, dom, theme, restyle), outdir, tier = args
    out = []
    metas = {}
    for d in build_group(seed, ft, dom, 3, theme, n_probes=3, restyle=restyle, tier=tier):
        sid = d.spec.spec_id
        png = Path(outdir) / f"{sid}.png"
        if sid not in metas:
            metas[sid] = render_dashboard(d.spec, png)
        out.append((d.task.model_dump_json(), d.spec.model_dump_json(), metas[sid].model_dump_json(), str(png)))
    return out


def _load(rows):
    from dashguard.models import DashboardSpec, RenderMeta

    return [(Task.model_validate_json(t), DashboardSpec.model_validate_json(s), RenderMeta.model_validate_json(m), Path(p))
            for t, s, m, p in rows]


@pytest.fixture(scope="module")
def hard_items(tmp_path_factory):
    out = tmp_path_factory.mktemp("hard_items")
    with ProcessPoolExecutor(min(6, len(CELLS))) as ex:
        parts = list(ex.map(_work, [(c, str(out), "hard") for c in CELLS]))
    return _load([r for p in parts for r in p])


@pytest.fixture(scope="module")
def standard_items(tmp_path_factory):
    out = tmp_path_factory.mktemp("std_items")
    parts = [_work((c, str(out), "standard")) for c in CELLS[:6]]
    return _load([r for p in parts for r in p])


def _validate(it, task=None):
    t, s, m, p = it
    task = task or t
    return validate_task(task, s, m, p, task.fault)


def test_thresholds_follow_the_task_tier():
    std = Task.model_validate({"task_id": "x", "family": "audit", "question": "q", "answer": {"kind": "bool", "value": True},
                               "spec_id": "s", "image_path": "images/s.png", "group_id": "g"})
    hard = std.model_copy(update={"meta": {"tier": "hard"}})
    bogus = std.model_copy(update={"meta": {"tier": "weird"}})
    assert thresholds_for(std)["min_label_gap_px"] == T["min_label_gap_px"] == TIERS["standard"].accept.min_label_gap_px
    assert thresholds_for(bogus) == thresholds_for(std)  # an unknown tag never loosens anything
    a = TIERS["hard"].accept
    th = thresholds_for(hard)
    assert (th["min_rel_diff"], th["min_label_gap_px"], th["min_label_gap_frac"], th["min_gap_px"], th["min_status_margin"]) == \
        (a.min_rel_diff, a.min_label_gap_px, a.min_label_gap_frac, a.probe_min_gap_px, a.min_status_margin)
    assert th["min_swatch_dist"] == T["min_swatch_dist"]  # the colour floor is not relaxed


def test_hard_sample_has_every_family_and_validates_without_rejection(hard_items):
    assert len(hard_items) >= 60
    assert all(it[0].meta["tier"] == "hard" for it in hard_items)
    fam = {(it[0].family, (it[0].fault.fault_type if it[0].fault else FaultType.NONE).value) for it in hard_items}
    assert {f for _, f in fam if f != "none"} == {f.value for f in FaultType if f is not FaultType.NONE}
    bad = []
    for it in hard_items:
        rep = _validate(it)
        if not rep.passed:
            bad.append((it[0].task_id, [(c.name, c.detail[:160]) for c in rep.checks if not c.passed]))
        assert not [c for c in rep.checks if c.name == "visual_dependence" and not c.passed], it[0].task_id
    assert not bad, bad[:3]


def test_hard_faults_are_too_subtle_for_the_standard_floors_so_the_tier_tag_matters(hard_items):
    """The same task validated as 'standard' is rejected for visibility (value 2-5% < 8%, label gap 10-14% < 12%/30 px)."""
    n = {"value_mismatch": 0, "label_geometry_mismatch": 0}
    for it in hard_items:
        t = it[0]
        if t.family != "audit" or t.fault is None or t.fault.fault_type.value not in n:
            continue
        assert _validate(it).passed
        as_standard = t.model_copy(update={"meta": {k: v for k, v in t.meta.items() if k != "tier"}})
        rep = _validate(it, as_standard)
        if t.fault.fault_type is FaultType.VALUE_MISMATCH or t.fault.details["gap_frac_of_axis"] < 0.12 + 1e-9:
            assert not rep.passed
            assert any(c.name == "evidence_sufficiency" and "too subtle" in c.detail for c in rep.checks if not c.passed)
            n[t.fault.fault_type.value] += 1
    assert n["value_mismatch"] >= 2 and n["label_geometry_mismatch"] >= 1, n


def test_a_hard_tag_never_hides_a_fault_below_the_hard_floor(hard_items):
    """Sub-floor versions of hard faults are rejected even with the hard tag."""
    c = MU.Ctx(hard_items, np.random.default_rng(1), Path(tempfile.mkdtemp(prefix="tier_mut_")))
    made = 0
    for it in hard_items:
        if it[0].family != "audit" or it[0].fault is None:
            continue
        mu = MU.m_subtle_fault(it, c)
        if mu is None:
            continue
        made += 1
        rep = validate_task(mu.task, mu.spec, mu.meta, mu.path, mu.fault)
        assert not rep.passed, (it[0].task_id, mu.desc)
        assert [ch.name for ch in rep.checks if not ch.passed] == ["evidence_sufficiency"], mu.desc
    assert made >= 4


def test_status_value_on_threshold_is_rejected_by_the_independent_margin_check(hard_items):
    c = MU.Ctx(hard_items, np.random.default_rng(2), Path(tempfile.mkdtemp(prefix="tier_mut_")))
    made = 0
    for it in hard_items:
        mu = MU.m_status_on_threshold(it, c)
        if mu is None:
            continue
        made += 1
        rep = validate_task(mu.task, mu.spec, mu.meta, mu.path, mu.fault)
        failed = [ch for ch in rep.checks if not ch.passed and ch.severity == "error"]
        assert [ch.name for ch in failed] == ["evidence_sufficiency"] and "threshold" in failed[0].detail, mu.desc
    assert made >= 4


def test_probe_gap_below_the_hard_floor_is_rejected(hard_items):
    c = MU.Ctx(hard_items, np.random.default_rng(3), Path(tempfile.mkdtemp(prefix="tier_mut_")))
    made = 0
    for it in hard_items:
        mu = MU.m_probe_gap_below_floor(it, c)
        if mu is None:
            continue
        made += 1
        rep = validate_task(mu.task, mu.spec, mu.meta, mu.path, mu.fault)
        failed = [ch for ch in rep.checks if not ch.passed and ch.severity == "error"]
        assert [ch.name for ch in failed] == ["evidence_sufficiency"] and "below the minimum 9" in failed[0].detail, mu.desc
    assert made >= 2


def test_missed_hard_faults_are_caught(hard_items):
    """A dashboard answered 'consistent' that really carries a hard-tier fault (of each type) is rejected."""
    rng = np.random.default_rng(4)
    c = MU.Ctx(hard_items, rng, Path(tempfile.mkdtemp(prefix="tier_mut_")))
    seen = set()
    for kind in MU.FAULTS:
        fn = MU._inject(kind)
        for it in hard_items:
            mu = fn(it, c)
            if mu is None:
                continue
            rep = validate_task(mu.task, mu.spec, mu.meta, mu.path, mu.fault)
            assert not rep.passed, (kind, it[0].task_id)
            seen.add(kind)
            break
    assert seen == set(MU.FAULTS)


def test_hard_only_mutators_do_nothing_on_standard_tasks(standard_items):
    c = MU.Ctx(standard_items, np.random.default_rng(5), Path(tempfile.mkdtemp(prefix="tier_mut_")))
    for it in standard_items:
        assert MU.m_status_on_threshold(it, c) is None
        assert MU.m_probe_gap_below_floor(it, c) is None


def test_reduced_mutation_suite_on_the_hard_sample_has_no_survivor(hard_items):
    rep = run_mutation_suite(hard_items, seed=0, max_per_kind=3, max_per_kind_render=2, workers=4)
    assert rep["survivors"] == [] and rep["catch_rate"] == 1.0
    assert rep["baseline_rejected"] == []
    assert {"status_value_on_threshold", "probe_gap_below_tier_floor"} <= set(rep["by_mutation"])
    assert rep["n_kinds"] >= 30
