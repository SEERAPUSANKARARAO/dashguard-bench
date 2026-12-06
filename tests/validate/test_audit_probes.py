"""The independent re-derivations: artifact-only audit detectors and probe re-derivation, on real renders."""
from __future__ import annotations

from collections import Counter

import pytest

from dashguard.models import AuditTruth, FaultType
from dashguard.validate import _img, _measure as M
from dashguard.validate._audit import audit_artifacts
from dashguard.validate._probes import rederive
from dashguard.validate._text import TextLayer

FAULTS = [f.value for f in FaultType if f is not FaultType.NONE]


def _audit(it):
    t, spec, meta, png = it
    return audit_artifacts(meta, _img.load_rgb(png), TextLayer(meta))


def test_audit_finds_the_injected_fault_and_nothing_else(sample):
    """Detector recall / precision against the declared truth (artifacts only: no spec, no fault record)."""
    hit, miss, extra = Counter(), Counter(), 0
    n_clean = 0
    for it in sample.items:
        t = it[0]
        if t.family != "audit":
            continue
        truth = AuditTruth.model_validate(t.answer.value)
        res = _audit(it)
        if truth.consistent:
            n_clean += 1
            extra += len(res.findings)
            continue
        found = [f for f in res.findings if f.fault_type == truth.fault_type.value and f.widget_title == truth.faulty_widget]
        # the label_geometry "visual" tasks are text-undetectable by design; every detector hit must still be right
        if found:
            hit[truth.fault_type.value] += 1
            assert not [f for f in res.findings if f not in found], (t.task_id, res.findings)
        else:
            miss[truth.fault_type.value] += 1
    assert n_clean > 20 and extra == 0, f"{extra} false findings on {n_clean} clean dashboards"
    for ft in FAULTS:
        n = hit[ft] + miss[ft]
        assert n >= 10, ft
        assert hit[ft] / n >= 0.95, f"{ft}: detected {hit[ft]}/{n}"


def test_audit_names_the_faulty_element(sample):
    seen = Counter()
    for it in sample.items:
        t = it[0]
        if t.family != "audit":
            continue
        truth = AuditTruth.model_validate(t.answer.value)
        if truth.fault_type not in (FaultType.LABEL_GEOMETRY_MISMATCH, FaultType.STATUS_THRESHOLD_MISMATCH,
                                    FaultType.LEGEND_SWAP, FaultType.VALUE_MISMATCH):
            continue
        fs = [f for f in _audit(it).findings if f.fault_type == truth.fault_type.value]
        if len(fs) == 1 and truth.faulty_element:
            want = truth.faulty_element.lower()
            if fs[0].elements:  # a detector may leave the element open (e.g. the odd table cell), never name a wrong one
                assert any(want == e.lower() or want in e.lower() or e.lower() in want for e in fs[0].elements), \
                    (t.task_id, fs[0].elements, truth.faulty_element)
                seen[truth.fault_type.value] += 1
    assert all(seen[k] >= 5 for k in ("label_geometry_mismatch", "status_threshold_mismatch", "legend_swap"))


def test_blank_panel_detector_ignores_filled_panels(sample):
    for it in sample.items[:80]:
        t = it[0]
        if t.family == "audit" and AuditTruth.model_validate(t.answer.value).fault_type is not FaultType.BLANK_PANEL:
            assert not _audit(it).of("blank_panel"), t.task_id


# --------------------------------------------------------------------------- probes
PROBE_TYPES = ["read_kpi", "table_lookup", "table_argmax", "table_count_above", "bar_read_value", "bar_argmax",
               "bar_compare", "line_peak", "line_value_at", "line_series_colour", "status_count", "status_colour_of"]


def test_every_probe_type_is_generated(probes):
    assert set(PROBE_TYPES) <= set(probes), set(PROBE_TYPES) - set(probes)


def _same_answer(t, d):
    a = t.answer
    v = d.value
    if a.kind.value == "number":
        tol = max(a.tolerance_abs or 0.0, 1e-9)
        return abs(float(v) - float(a.value)) <= (0.5 * tol if d.kind == "pixel" else tol)
    if a.kind.value in ("count",):
        return int(v) == int(a.value)
    if a.kind.value == "bool":
        return bool(v) == bool(a.value)
    return str(v).strip().lower() == str(a.value).strip().lower() or str(v) in a.accepted


@pytest.mark.parametrize("pt", PROBE_TYPES)
def test_probe_rederivation_matches_reference(sample, pt):
    n = bad = 0
    ok_paths = set()
    for it in sample.items:
        t, spec, meta, png = it
        if t.family != "probe" or t.probe_type != pt:
            continue
        d = rederive(pt, t.question, meta, _img.load_rgb(png))
        if not d.ok:  # allowed only for the occluded-marker defect (checked in test_calibration)
            assert pt.startswith("line_"), (t.task_id, d.detail)
            continue
        n += 1
        ok_paths.add(d.kind)
        bad += int(not _same_answer(t, d))
    assert n >= 8, f"only {n} {pt} probes in the sample"
    assert bad == 0, f"{bad}/{n} {pt} probes re-derived to a different answer"
    assert ok_paths <= {"text", "pixel"}


def test_rederive_unknown_and_malformed_questions_never_raise(sample):
    t, spec, meta, png = next(it for it in sample.items if it[0].family == "probe")
    arr = _img.load_rgb(png)
    assert not rederive("nope", t.question, meta, arr).ok
    for q in ("", "no quotes here", '"only one"', '"a" "b" "c" "d"', "\x00‮\"\"\"", "x" * 5000):
        for pt in PROBE_TYPES:
            d = rederive(pt, q, meta, arr)
            assert d.ok in (True, False)


def test_unknown_names_are_reported_missing(sample):
    t, spec, meta, png = next(it for it in sample.items if it[0].probe_type == "bar_read_value")
    q = t.question.replace(t.meta["category"], "Zzz Nowhere")
    d = rederive("bar_read_value", q, meta, _img.load_rgb(png))
    assert not d.ok


# --------------------------------------------------------------------------- targeted corruptions of real tasks
def _report_for(it, **changes):
    from dashguard.validate import validate_task
    t, spec, meta, png = it
    t = t.model_copy(update=changes.pop("task", {})) if "task" in changes else t
    return validate_task(t, changes.get("spec", spec), changes.get("meta", meta), changes.get("png", png),
                         changes.get("fault", t.fault))


def _failed(rep):
    return {c.name for c in rep.checks if not c.passed and c.severity == "error"}


def test_wrong_audit_widget_is_rejected(by_fault):
    for ft in FAULTS:
        t, spec, meta, png = by_fault[ft]
        truth = AuditTruth.model_validate(t.answer.value)
        other = next(w.title for w in spec.widgets if w.title != truth.faulty_widget)
        bad = t.model_copy(update={"answer": t.answer.model_copy(update={"value": truth.model_copy(update={"faulty_widget": other}).model_dump(mode="json")})})
        assert _failed(_report_for((bad, spec, meta, png), fault=t.fault)) , ft


def test_clean_task_declared_faulty_is_rejected(sample):
    it = next(it for it in sample.items if it[0].family == "audit" and it[0].fault is None)
    t, spec, meta, png = it
    truth = AuditTruth.model_validate(t.answer.value)
    assert truth.consistent
    bad_truth = truth.model_copy(update={"consistent": False, "fault_type": FaultType.BLANK_PANEL,
                                         "faulty_widget": spec.widgets[0].title})
    bad = t.model_copy(update={"answer": t.answer.model_copy(update={"value": bad_truth.model_dump(mode="json")})})
    assert _failed(_report_for((bad, spec, meta, png), fault=None))


def test_wrong_probe_answers_are_rejected(probes):
    for pt, it in probes.items():
        t, spec, meta, png = it
        a = t.answer
        if a.kind.value == "number":
            newv = a.value * 1.5 + 17
        elif a.kind.value == "count":
            newv = int(a.value) + 2
        elif a.kind.value == "bool":
            newv = not a.value
        else:
            opts = [o for o in (a.options or []) if o != a.value]
            if not opts:
                continue
            newv = opts[0]
        bad = t.model_copy(update={"answer": a.model_copy(update={"value": newv})})
        assert _failed(_report_for((bad, spec, meta, png), fault=t.fault)), pt


def test_pixel_edit_with_repaired_hash_is_caught_by_rederivation(probes, tmp_path):
    """Bar probe whose decisive bar is shortened in the PNG; the stored hashes are repaired afterwards."""
    import hashlib
    import numpy as np
    from PIL import Image

    t, spec, meta, png = probes["bar_read_value"]
    arr = np.array(Image.open(png).convert("RGB"))
    wid = t.meta["widget_id"]
    box = next(b for b in meta.bars if b.widget_id == wid and b.category == t.meta["category"]).bbox
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    cut = max(12, (y1 - y0) // 3)
    bg = tuple(arr[y0 - 6, x0 - 6]) if y0 > 6 else (255, 255, 255)
    arr[y0:y0 + cut, x0:x1] = bg
    p2 = tmp_path / "edited.png"
    Image.fromarray(arr).save(p2)
    meta2 = meta.model_copy(update={"image_sha256": hashlib.sha256(p2.read_bytes()).hexdigest()})
    rep = _report_for((t, spec, meta2, p2), meta=meta2, png=p2, fault=t.fault)
    assert {"pixel_rederivation"} & _failed(rep) or {"text_layer_rederivation"} & _failed(rep)


def test_image_integrity_catches_a_plain_edit(probes, tmp_path):
    import numpy as np
    from PIL import Image

    t, spec, meta, png = probes["status_count"]
    arr = np.array(Image.open(png).convert("RGB"))
    arr[5:9, 5:9] = (1, 2, 3)
    p2 = tmp_path / "e.png"
    Image.fromarray(arr).save(p2)
    assert "image_integrity" in _failed(_report_for((t, spec, meta, p2), png=p2, fault=t.fault))


def test_light_recoloured_in_pixels_is_caught(by_fault, tmp_path):
    """status_threshold_mismatch: repaint the red/amber light in the PNG (hash repaired): disagrees with the answer."""
    import hashlib
    import numpy as np
    from PIL import Image

    t, spec, meta, png = by_fault["status_threshold_mismatch"]
    truth = AuditTruth.model_validate(t.answer.value)
    arr = np.array(Image.open(png).convert("RGB"))
    wid = next(w.id for w in spec.widgets if w.title == truth.faulty_widget)
    cands = [x for x in meta.lights if x.widget_id == wid]
    # repaint every light of the panel to the first light's colour: the faulty light no longer deviates
    ref = tuple(arr[int((cands[0].bbox[1] + cands[0].bbox[3]) / 2), int((cands[0].bbox[0] + cands[0].bbox[2]) / 2)])
    for x in cands:
        x0, y0, x1, y1 = (int(round(v)) for v in x.bbox)
        arr[y0:y1, x0:x1] = ref
    p2 = tmp_path / "l.png"
    Image.fromarray(arr).save(p2)
    meta2 = meta.model_copy(update={"image_sha256": hashlib.sha256(p2.read_bytes()).hexdigest()})
    assert _failed(_report_for((t, spec, meta2, p2), meta=meta2, png=p2, fault=t.fault))


def test_measure_modules_agree_on_every_axis_of_the_sample(sample):
    """Axis calibration from tick-label text equals the renderer's own pixel hints on every chart of 40 dashboards."""
    seen = set()
    n = 0
    for t, spec, meta, png in sample.items:
        if spec.spec_id in seen or len(seen) >= 40:
            continue
        seen.add(spec.spec_id)
        tl = TextLayer(meta)
        for ax in meta.axes:
            cal = M.calibrate_axis(tl, ax.widget_id)
            assert cal is not None and abs(cal.row_of(ax.v_min) - ax.px_at_min) < 1.0
            n += 1
    assert n >= 40


# --------------------------------------------------------------------------- hidden line markers (synthetic geometry)
def _lm(series, others):
    from types import SimpleNamespace

    from dashguard.validate._measure import PointMeas

    def pts(rows):
        return [None if r is None else PointMeas(x=10.0 * i, y=float(r), value=1000.0 - r, area=30) for i, r in enumerate(rows)]

    n = len(series)
    return SimpleNamespace(points={"S": pts(series), "O": pts(others)}, x_labels=[f"L{i}" for i in range(n)])


@pytest.mark.parametrize("series,others,kind,want", [
    # decisive marker visible; a hidden competitor (index 0) can only be near the covering marker (row 300 +- 12)
    ([None, 200, 120, 180], [300, 260, 250, 240], "highest", "L2"),
    # the hidden marker might be as high as row 180 (covering marker 192 - 12): cannot rule it out against row 185
    ([None, 200, 185, 190], [192, 260, 250, 240], "highest", None),
    # the decisive marker (lowest value) is itself the hidden one: not certifiable
    ([None, 100, 120, 110], [250, 130, 140, 150], "lowest", None),
    # lowest value visible at index 2, hidden marker covered by a high marker: dominated
    ([None, 100, 300, 110], [100, 130, 140, 150], "lowest", "L2"),
    # nothing covers the hidden marker (no other series at that x): cannot bound it
    ([None, 100, 300, 110], [None, 130, 140, 150], "lowest", None),
])
def test_hidden_marker_must_not_be_able_to_decide(monkeypatch, series, others, kind, want):
    from dashguard.validate import _probes as P

    lm = _lm(series, others)
    monkeypatch.setattr(P, "_line", lambda names, tl, arr, d: (lm, "S"))
    d = P.line_peak(f'... "W" reach its {kind} value', ["T", "S"], None, None, P.Derived())
    if want is None:
        assert not d.ok and "hidden behind another series" in d.detail
    else:
        assert d.ok and d.value == want and d.margin_ok
