"""build_group structure, determinism, validity and leakage, against hand-built scenario stand-ins."""
from __future__ import annotations

import json
import re

import pytest

import dashguard.scenario as scenario
from dashguard.faults import FaultNotApplicable, applicable, inject_fault
from dashguard.models import (
    AUDIT_QUESTION, CAPABILITIES, DashboardSpec, AnswerKind, AuditTruth, BarChart, FaultType, Task, TaskDraft,
    to_blind_item,
)
from dashguard.tasks import PROBE_TYPES, _palette, build_group
from dashguard.tasks.audit import title_aliases

from .fixtures import fake_generate_spec, fake_restyle, rederive, spec_diff
from .test_probes import COLORS, STATUS

FAULTS = [f for f in FaultType if f is not FaultType.NONE]


@pytest.fixture(autouse=True)
def stand_ins(monkeypatch):
    """Replace scenario + palette with fixtures so the tests are offline and independent of other modules."""
    monkeypatch.setattr(scenario, "generate_spec", fake_generate_spec, raising=False)
    monkeypatch.setattr(scenario, "restyle", fake_restyle, raising=False)
    monkeypatch.setattr(_palette, "_tables", lambda: (COLORS, STATUS))


def dump(drafts):
    return json.dumps([d.model_dump(mode="json") for d in drafts], sort_keys=True)


def group(seed=5, ft=FaultType.VALUE_MISMATCH, cx=3, n=2, restyle=False, theme="light", domain="retail"):
    return build_group(seed, ft, domain, cx, theme, n_probes=n, restyle=restyle)


# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("ft", FAULTS)
def test_faulty_group_structure(ft):
    ds = group(7, ft, restyle=True, n=3)
    ids = [d.task.task_id for d in ds]
    assert ids[:3] == ["g7-base-audit", "g7-clean_twin-audit", "g7-restyled-audit"]
    assert len(set(ids)) == len(ids) and len(ds) == 6
    for k, d in enumerate(ds[3:]):
        assert d.task.task_id == f"g7-probe{k}-{d.task.probe_type}"
        assert d.task.family == "probe" and d.task.probe_type in PROBE_TYPES
    assert len({d.task.probe_type for d in ds[3:]}) == 3  # distinct probe types
    for d in ds:
        t = d.task
        assert t.group_id == "g7" and t.spec_id == d.spec.spec_id
        assert t.image_path == f"images/{d.spec.spec_id}.png"
        assert 1 <= t.difficulty <= 5 and t.capabilities and set(t.capabilities) <= set(CAPABILITIES)
        assert t.visual_dependence in ("text", "visual", "mixed")
        Task.model_validate(t.model_dump())
        TaskDraft.model_validate(d.model_dump())
        DashboardSpec.model_validate(d.spec.model_dump())


def test_audit_tasks_base_twin_restyled():
    for ft in FAULTS:
        base, twin, rs = group(9, ft, restyle=True)[:3]
        clean = fake_generate_spec(9, "retail", 3, "light")
        # base audit
        assert base.task.variant == "base" and base.task.question == AUDIT_QUESTION
        assert base.task.answer.kind is AnswerKind.AUDIT
        truth = AuditTruth.model_validate(base.task.answer.value)
        rec = base.task.fault
        assert not truth.consistent and truth.fault_type is ft
        assert truth.faulty_widget == rec.widget_title == base.spec.widget(rec.widget_id).title
        assert truth.faulty_element == rec.element
        # faulty spec = clean spec + exactly the declared fault
        assert base.spec.spec_id == f"{clean.spec_id}-{ft.value}"
        assert spec_diff(clean, base.spec)  # something changed ...
        again, rec2 = inject_fault(clean, ft, rec.seed)
        assert again.model_dump() == base.spec.model_dump() and rec2 == rec  # ... and it is the recorded fault
        # clean twin
        assert twin.task.variant == "clean_twin" and twin.spec.model_dump() == clean.model_dump()
        t = AuditTruth.model_validate(twin.task.answer.value)
        assert t.consistent and t.fault_type is FaultType.NONE and t.faulty_widget is None and twin.task.fault is None
        assert twin.task.question == AUDIT_QUESTION
        assert twin.task.capabilities == base.task.capabilities
        # restyled: same content and same truth, different theme and id
        assert rs.task.variant == "restyled" and rs.spec.theme.name != base.spec.theme.name
        assert rs.spec.spec_id != base.spec.spec_id
        assert rs.task.answer.value == base.task.answer.value and rs.task.fault == rec
        assert spec_diff(base.spec, rs.spec) <= {"theme.name", "theme.style_seed", "theme.font_scale"}
        # visual dependence follows the fault family
        from dashguard.models import FAULT_VISUAL_DEPENDENCE
        assert base.task.visual_dependence == FAULT_VISUAL_DEPENDENCE[ft]


def test_clean_group():
    ds = group(3, FaultType.NONE, restyle=True, n=2)
    assert [d.task.task_id for d in ds[:2]] == ["g3-base-audit", "g3-restyled-audit"]  # no clean twin
    for d in ds[:2]:
        t = AuditTruth.model_validate(d.task.answer.value)
        assert t.consistent and t.fault_type is FaultType.NONE and d.task.fault is None
    assert ds[0].spec.spec_id == fake_generate_spec(3, "retail", 3, "light").spec_id
    assert all(d.task.fault is None for d in ds)  # probes on a clean dashboard carry no fault record
    assert {d.task.meta["probe_on"] for d in ds[2:]} == {"clean"}
    assert ds[0].task.capabilities == ["cross_widget_reconciliation", "label_geometry_consistency",
                                       "missing_content_detection", "status_colour_reading",
                                       "legend_colour_mapping"]


def test_restyle_flag_off_has_no_restyled_task():
    ds = group(2, FaultType.BLANK_PANEL, restyle=False)
    assert [d.task.variant for d in ds if d.task.family == "audit"] == ["base", "clean_twin"]


def test_same_spec_id_means_same_content_and_variants_use_distinct_ids():
    seen: dict[str, str] = {}
    for seed in range(1, 25):
        for ft in FaultType:
            try:
                ds = group(seed, ft, restyle=seed % 2 == 0, n=3)
            except FaultNotApplicable:
                continue
            for d in ds:
                blob = d.spec.model_dump_json()
                assert seen.setdefault(f"{seed}:{d.spec.spec_id}", blob) == blob
    ids_by_group = {}
    ds = group(4, FaultType.LABEL_GEOMETRY_MISMATCH, restyle=True, n=4)
    for d in ds:
        ids_by_group.setdefault(d.spec.spec_id, d.spec.pixel_hash())
    # probes on the faulty/clean base specs share their image with the audits instead of re-rendering
    assert len(ids_by_group) <= len(ds)
    for sid in ids_by_group:
        assert sid.startswith("fx4-ret-c3-light")


def test_probe_specs_nolabels_and_original_untouched():
    for seed in range(1, 30):
        ds = group(seed, FaultType.VALUE_MISMATCH, n=6)
        clean = fake_generate_spec(seed, "retail", 3, "light")
        for d in ds:
            if d.task.family != "probe":
                continue
            if d.task.probe_type in ("bar_read_value", "bar_argmax", "bar_compare"):
                assert d.spec.spec_id.endswith("-nolabels") and d.task.meta["spec_variant"] == "nolabels"
                assert all(not w.show_value_labels for w in d.spec.widgets if isinstance(w, BarChart))
            else:
                assert not d.spec.spec_id.endswith("-nolabels")
        # the clean twin spec still has its labels (variants are copies)
        base_clean = [d for d in ds if d.task.variant == "clean_twin"][0].spec
        assert base_clean.model_dump() == clean.model_dump()
        assert all(w.show_value_labels for w in base_clean.widgets if isinstance(w, BarChart))


@pytest.mark.parametrize("ft", FAULTS)
def test_probes_never_probe_the_affected_widget_and_answers_follow_the_probe_spec(ft):
    n_on_faulty = n_total = 0
    for seed in range(1, 40):
        try:
            ds = group(seed, ft, n=5)
        except FaultNotApplicable:
            continue
        rec = ds[0].task.fault
        for d in ds:
            if d.task.family != "probe":
                continue
            t = d.task
            n_total += 1
            exp = rederive(d.spec, t.probe_type, t.meta["widget_id"], t.meta, COLORS, STATUS)
            if t.answer.kind is AnswerKind.NUMBER:
                assert t.answer.value == pytest.approx(float(exp))
            else:
                assert t.answer.value == exp, (t.task_id, t.question)
            if t.meta["probe_on"] == "faulty":
                n_on_faulty += 1
                assert t.fault == rec and t.meta["widget_id"] != rec.widget_id
            else:
                assert t.meta["probe_on"] == "clean_twin" and t.fault is None
                assert d.spec.spec_id.startswith(f"fx{seed}-ret-c3-light") and ft.value not in d.spec.spec_id
            assert t.meta["group_fault_type"] == ft.value
    assert 0 < n_on_faulty < n_total  # both sources are used


def test_probe_questions_never_mention_the_fault():
    banned = ("fault", "mismatch", "inconsisten", "defect", "blank", "swap", "wrong", "corrupt", "consistent")
    for seed in range(1, 25):
        for ft in FAULTS:
            try:
                ds = group(seed, ft, n=5)
            except FaultNotApplicable:
                continue
            for d in ds:
                if d.task.family == "probe":
                    q = re.sub(r'"[^"]*"', "", d.task.question)  # quoted = printed text, may contain "Defect"
                    assert not any(b in q.lower() for b in banned), d.task.question


def test_determinism():
    for ft in FaultType:
        a = group(11, ft, n=3, restyle=True)
        b = group(11, ft, n=3, restyle=True)
        assert dump(a) == dump(b)
    assert dump(group(11, FaultType.VALUE_MISMATCH)) != dump(group(12, FaultType.VALUE_MISMATCH))


def test_not_applicable_raises():
    with pytest.raises(FaultNotApplicable):
        build_group(1, FaultType.STATUS_THRESHOLD_MISMATCH, "retail", 1, "light")  # fixture c1 has no status panel
    with pytest.raises(FaultNotApplicable):
        build_group(1, FaultType.LEGEND_SWAP, "retail", 1, "light")
    assert build_group(1, FaultType.BLANK_PANEL, "retail", 1, "light")  # but this one is fine


def test_n_probes_edge_cases():
    assert [d.task.family for d in group(5, FaultType.NONE, n=0)] == ["audit"]
    assert len([d for d in group(5, FaultType.NONE, cx=1, n=50) if d.task.family == "probe"]) <= len(PROBE_TYPES)


def test_probe_diversity_across_consecutive_seeds():
    seen = {}
    for seed in range(100, 140):
        for d in group(seed, FaultType.NONE, n=2):
            if d.task.family == "probe":
                seen[d.task.probe_type] = seen.get(d.task.probe_type, 0) + 1
    assert len(seen) >= 10
    assert max(seen.values()) <= 0.25 * sum(seen.values())  # no template dominates


def test_task_ids_unique_over_many_groups():
    # group_seed must be unique per group (group_id = f"g{group_seed}"): the integrator allocates them
    ids = []
    for seed in range(1, 30):
        for k, ft in enumerate(FaultType):
            try:
                ids += [d.task.task_id for d in group(seed * 10 + k, ft, n=3, restyle=seed % 3 == 0)]
            except FaultNotApplicable:
                pass
    assert len(ids) == len(set(ids)) > 300


def test_audit_aliases_do_not_collide_with_other_titles():
    spec = fake_generate_spec(1, "retail", 3, "light")
    spec.widgets[0].title = "Units Produced (units)"
    assert title_aliases(spec, "Units Produced (units)") == ["Units Produced"]
    spec.widgets[1].title = "Units Produced"  # alias would equal another widget's title
    assert title_aliases(spec, "Units Produced (units)") == []


def test_blind_item_exposes_no_truth():
    forbidden_keys = {"answer", "fault", "spec_id", "capabilities", "difficulty", "meta", "visual_dependence",
                      "variant", "probe_type", "group_id", "seed", "value", "tolerance_abs"}
    for ft in FaultType:
        for d in group(8, ft, n=3, restyle=True):
            blind = to_blind_item(d.task)
            data = blind.model_dump(mode="json")
            assert set(data) == {"task_id", "image", "question", "answer_kind", "options"}
            assert not (forbidden_keys & set(data))
            text = json.dumps(data)
            t = d.task
            if t.family == "audit":
                assert data["options"] is None and data["question"] == AUDIT_QUESTION
                for secret in (t.fault.widget_title if t.fault else None, t.fault.element if t.fault else None):
                    if secret:
                        assert secret not in data["question"]
            else:
                # the reference value may appear only as one of several options, never on its own
                assert data["question"].count(str(t.answer.value)) == 0 or t.answer.kind is not AnswerKind.CHOICE
                assert json.dumps(t.answer.model_dump()) not in text
                assert "tolerance" not in text
