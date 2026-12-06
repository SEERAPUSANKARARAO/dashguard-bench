"""Sweep against the real dashguard.scenario / dashguard.render.palette (skipped if either is missing)."""
from __future__ import annotations

import collections

import pytest

from dashguard.faults import FaultNotApplicable, applicable
from dashguard.models import (
    DOMAINS, THEME_NAMES, AnswerKind, AuditTruth, BarChart, DashboardSpec, FaultType, Task, TaskDraft,
)
from dashguard.tasks import PROBE_TYPES, build_group

from .fixtures import rederive, spec_diff

scenario = pytest.importorskip("dashguard.scenario")
palette = pytest.importorskip("dashguard.render.palette")
if not (hasattr(scenario, "generate_spec") and hasattr(scenario, "restyle")):  # pragma: no cover
    pytest.skip("dashguard.scenario is incomplete", allow_module_level=True)

SEEDS = range(1, 11)


def groups():
    for seed in SEEDS:
        for di, dom in enumerate(DOMAINS):
            for cx in (1, 2, 3):
                for k, ft in enumerate(FaultType):
                    gseed = ((seed * 3 + di) * 3 + cx) * 10 + k  # unique group seed per group
                    yield gseed, seed, dom, cx, ft


def test_real_scenario_sweep():
    counts = collections.Counter()
    all_ids = set()
    probes = collections.Counter()
    on_faulty = 0
    for gseed, seed, dom, cx, ft in groups():
        theme = THEME_NAMES[seed % len(THEME_NAMES)]
        spec = scenario.generate_spec(gseed, dom, cx, theme)
        app = applicable(spec, ft)
        if cx >= 2:
            assert app, f"fault {ft.value} must be applicable at complexity>=2 (seed {gseed}, {dom})"
        if not app:
            with pytest.raises(FaultNotApplicable):
                build_group(gseed, ft, dom, cx, theme, n_probes=3, restyle=True)
            counts["skipped"] += 1
            continue
        ds = build_group(gseed, ft, dom, cx, theme, n_probes=3, restyle=(seed % 2 == 0))
        counts["groups"] += 1
        audit_variants = [d.task.variant for d in ds if d.task.family == "audit"]
        want = ["base"] if ft is FaultType.NONE else ["base", "clean_twin"]
        assert audit_variants == want + (["restyled"] if seed % 2 == 0 else [])
        assert sum(d.task.family == "probe" for d in ds) == 3
        specs_by_id: dict[str, str] = {}
        for d in ds:
            t = d.task
            Task.model_validate(t.model_dump())
            TaskDraft.model_validate(d.model_dump())
            DashboardSpec.model_validate(d.spec.model_dump())
            assert t.task_id not in all_ids
            all_ids.add(t.task_id)
            assert t.image_path == f"images/{d.spec.spec_id}.png" == f"images/{t.spec_id}.png"
            assert specs_by_id.setdefault(d.spec.spec_id, d.spec.model_dump_json()) == d.spec.model_dump_json()
            if t.family == "audit":
                truth = AuditTruth.model_validate(t.answer.value)
                assert truth.consistent == (t.fault is None or t.fault.fault_type is FaultType.NONE)
                if not truth.consistent:
                    w = d.spec.widget_by_title(truth.faulty_widget)  # exact printed title exists
                    assert w.id == t.fault.widget_id
            else:
                probes[t.probe_type] += 1
                exp = rederive(d.spec, t.probe_type, t.meta["widget_id"], t.meta, palette.COLOR_NAMES,
                               palette.STATUS_COLOR_NAMES)
                if t.answer.kind is AnswerKind.NUMBER:
                    assert t.answer.value == pytest.approx(float(exp))
                    assert t.answer.tolerance_abs and t.answer.tolerance_abs > 0
                else:
                    assert t.answer.value == exp, t.task_id
                if t.fault is not None:
                    on_faulty += 1
                    assert t.meta["widget_id"] != t.fault.widget_id
                if t.probe_type in ("bar_read_value", "bar_argmax", "bar_compare"):
                    assert all(not w.show_value_labels for w in d.spec.widgets if isinstance(w, BarChart))
        if ft is not FaultType.NONE:
            base, twin = ds[0], ds[1]
            assert spec_diff(twin.spec, base.spec), "fault must change the spec"
    assert counts["groups"] > 450
    assert set(probes) == set(PROBE_TYPES), f"templates never produced on real specs: {set(PROBE_TYPES) - set(probes)}"
    assert on_faulty > 0


def test_real_specs_fault_thresholds():
    from dashguard.faults import inject_fault

    for seed in range(1, 40):
        for dom in DOMAINS:
            spec = scenario.generate_spec(seed, dom, 3, "light")
            assert scenario.check_clean_invariants(spec) == []
            _, vm = inject_fault(spec, FaultType.VALUE_MISMATCH, seed)
            assert vm.details["rel_diff"] >= 0.08
            faulty, lg = inject_fault(spec, FaultType.LABEL_GEOMETRY_MISMATCH, seed)
            d = lg.details
            assert d["gap_frac_of_axis"] >= 0.22 and d["gap_px_est"] >= 60
            w = faulty.widget(lg.widget_id)
            assert max(w.drawn_values) <= w.y_max
            _, st = inject_fault(spec, FaultType.STATUS_THRESHOLD_MISMATCH, seed)
            assert st.details["drawn_state"] != st.details["true_state"]
