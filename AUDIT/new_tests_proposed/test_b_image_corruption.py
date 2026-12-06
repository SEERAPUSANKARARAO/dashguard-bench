"""GROUP B: image corruption against the independent validator.

Every attack is applied to a task that PASSES validation, with the attacker repairing meta.image_sha256
(strong attacker: only the independent pixel/text re-derivation can notice). A test PASSES when the
validator rejects the mutant. Attacks that the red-team found to SUCCEED are marked
``xfail(strict=True)`` with the reason, so the suite stays green today and turns red (XPASS) once fixed.
"""
from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

from redteam_lib import (clean_audit, failed, faulty_audit, items, need_dataset, pick, probe, rgb, save_png,
                         validate)


def _baseline_ok(it):
    assert validate(it).passed, "baseline task must pass before it is attacked"


# --- B1-B5: file-level corruption -------------------------------------------------------------
def test_truncated_png_rejected(tmp_path):
    it = pick(faulty_audit("legend_swap"))[0]
    _baseline_ok(it)
    data = it[3].read_bytes()
    p = tmp_path / "trunc.png"
    p.write_bytes(data[: len(data) // 2])
    import hashlib
    rep = validate(it, path=p, sha=hashlib.sha256(p.read_bytes()).hexdigest())
    assert not rep.passed and "image_integrity" in failed(rep)


def test_empty_png_rejected(tmp_path):
    it = pick(clean_audit)[0]
    p = tmp_path / "empty.png"
    p.write_bytes(b"")
    import hashlib
    rep = validate(it, path=p, sha=hashlib.sha256(b"").hexdigest())
    assert not rep.passed


def test_missing_image_rejected(tmp_path):
    it = pick(clean_audit)[0]
    rep = validate(it, path=tmp_path / "nope.png")
    assert not rep.passed and "image_integrity" in failed(rep)


def test_swapped_image_with_clean_twin_rejected(tmp_path):
    """Faulty task given its clean twin's image (hash repaired)."""
    by_group = {}
    for it in items():
        by_group.setdefault(it[0].group_id, {})[it[0].variant] = it
    g = next(v for v in by_group.values() if "base" in v and "clean_twin" in v and v["base"][0].fault is not None)
    base, twin = g["base"], g["clean_twin"]
    arr = rgb(twin)
    p, sha = save_png(arr, tmp_path, "twin.png")
    rep = validate(base, path=p, sha=sha)
    assert not rep.passed


@pytest.mark.parametrize("w,h", [(800, 500), (3200, 2000), (1600, 999), (1601, 1000)])
def test_resized_image_rejected(tmp_path, w, h):
    it = pick(faulty_audit("label_geometry_mismatch"))[0]
    im = Image.open(it[3]).convert("RGB").resize((w, h), Image.LANCZOS)
    p = tmp_path / "rs.png"
    im.save(p)
    import hashlib
    rep = validate(it, path=p, sha=hashlib.sha256(p.read_bytes()).hexdigest())
    assert not rep.passed


# --- B6-B10: pixel edits of the evidence ---------------------------------------------------------
def _bar_edit(it, delta_px):
    arr = rgb(it)
    m = it[2]
    b = [b for b in m.bars][0]
    x0, y0, x1, y1 = (int(v) for v in b.bbox)
    bg = arr[max(y0 - 3, 0), x0 - 6]
    new = arr.copy()
    new[y0:y1 + 1, x0:x1 + 1] = bg
    ny0 = min(max(y0 + delta_px, 0), y1 - 2)
    new[ny0:y1 + 1, x0:x1 + 1] = np.array(b.color_rgb, dtype=np.uint8)
    return new


def test_move_bar_on_clean_dashboard_rejected(tmp_path):
    it = next(i for i in pick(clean_audit, n=20) if i[2].bars and any(t.role == "bar_label" for t in i[2].texts))
    p, sha = save_png(_bar_edit(it, 60), tmp_path, "bar.png")
    rep = validate(it, path=p, sha=sha)
    assert not rep.passed


def test_recolour_status_light_rejected(tmp_path):
    it = next(i for i in pick(clean_audit, n=30) if i[2].lights)
    lb = it[2].lights[0]
    arr = rgb(it)
    x0, y0, x1, y1 = (int(v) for v in lb.bbox)
    sub = arr[y0:y1, x0:x1].astype(int)
    mask = np.abs(sub - np.array(lb.color_rgb)).sum(2) < 40
    other = {"ok": (196, 22, 42), "warn": (18, 160, 90), "alert": (18, 160, 90)}[lb.drawn_state]
    sub[mask] = other
    arr[y0:y1, x0:x1] = sub
    p, sha = save_png(arr, tmp_path, "light.png")
    assert not validate(it, path=p, sha=sha).passed


def test_swap_legend_swatches_rejected(tmp_path):
    it = next(i for i in pick(clean_audit, n=40) if len([s for s in i[2].swatches]) >= 2)
    s0, s1 = it[2].swatches[:2]
    arr = rgb(it)
    a = tuple(int(v) for v in s0.bbox)
    b = tuple(int(v) for v in s1.bbox)
    c0, c1 = np.array(s0.color_rgb, dtype=np.uint8), np.array(s1.color_rgb, dtype=np.uint8)
    for box, old, new in ((a, c0, c1), (b, c1, c0)):
        x0, y0, x1, y1 = box
        sub = arr[y0:y1, x0:x1].astype(int)
        mask = np.abs(sub - old.astype(int)).sum(2) < 40
        sub[mask] = new
        arr[y0:y1, x0:x1] = sub
    p, sha = save_png(arr, tmp_path, "sw.png")
    assert not validate(it, path=p, sha=sha).passed


def test_paint_over_bar_label_rejected(tmp_path):
    it = next(i for i in pick(faulty_audit("label_geometry_mismatch"), n=12))
    t = it[0].fault
    lab = [x for x in it[2].texts if x.role == "bar_label" and x.widget_id == t.widget_id][0]
    arr = rgb(it)
    x0, y0, x1, y1 = (int(v) for v in lab.bbox)
    arr[y0 - 1:y1 + 2, x0 - 1:x1 + 2] = arr[y0 - 4, x0 - 4]
    p, sha = save_png(arr, tmp_path, "paint.png")
    assert not validate(it, path=p, sha=sha).passed


def test_blank_a_content_panel_on_clean_dashboard_rejected(tmp_path):
    it = pick(clean_audit)[0]
    m = it[2]
    w = [w for w in m.widgets if w.widget_id in {b.widget_id for b in m.bars}][0]
    arr = rgb(it)
    x0, y0, x1, y1 = (int(v) for v in w.bbox)
    bgc = arr[y0 + 4, x0 + 4]
    arr[y0 + 50:y1 - 3, x0 + 3:x1 - 3] = bgc
    p, sha = save_png(arr, tmp_path, "blank.png")
    assert not validate(it, path=p, sha=sha).passed


@pytest.mark.parametrize("strength", [0.6, 0.85])
def test_low_contrast_whole_image_rejected(tmp_path, strength):
    it = pick(clean_audit)[0]
    arr = rgb(it).astype(float)
    bg = np.array([np.bincount(arr[..., c].astype(int).ravel()).argmax() for c in range(3)], dtype=float)
    out = (arr * (1 - strength) + bg * strength).round().astype(np.uint8)
    p, sha = save_png(out, tmp_path, "lc.png")
    assert not validate(it, path=p, sha=sha).passed


# --- B11: attacks the red-team found to SUCCEED (documented as strict xfail) -----------------------
def _paste_other_text(it, dst_text, src_item, src_text):
    """Copy the pixels of ``src_text`` (same box size) over ``dst_text``: the picture now shows a different
    string than the text layer (RenderMeta.texts) and the spec say."""
    arr = rgb(it)
    src = rgb(src_item)
    dx0, dy0, dx1, dy1 = (int(round(v)) for v in dst_text.bbox)
    w, h = dx1 - dx0, dy1 - dy0
    sx0, sy0 = int(round(src_text.bbox[0])), int(round(src_text.bbox[1]))
    arr[dy0:dy0 + h, dx0:dx0 + w] = src[sy0:sy0 + h, sx0:sx0 + w]
    return arr


@pytest.mark.xfail(strict=True, reason="RED-TEAM B11 SUCCEEDED: the validator trusts RenderMeta.texts as 'what is printed'; "
                   "it never re-reads the glyphs, so a number changed in the PIXELS (spec/meta/answer untouched) passes")
def test_glyph_swap_creates_visible_value_mismatch_on_clean_dashboard_rejected(tmp_path):
    """Clean-labelled task whose picture now visibly shows two different totals (copy the faulty KPI value glyphs
    from the value_mismatch sibling into the clean twin). Expected: reject. Observed: accepted."""
    groups = {}
    for it in items():
        groups.setdefault(it[0].group_id, {})[it[0].variant] = it
    g = next(v for v in groups.values() if "clean_twin" in v and "base" in v
             and v["base"][0].fault is not None and v["base"][0].fault.fault_type.value == "value_mismatch"
             and v["base"][0].fault.details.get("slot") == "kpi.value")
    base, twin = g["base"], g["clean_twin"]
    wid = base[0].fault.widget_id
    d_text = next(x for x in twin[2].texts if x.widget_id == wid and x.role == "kpi_value")
    s_text = next(x for x in base[2].texts if x.widget_id == wid and x.role == "kpi_value")
    assert d_text.text != s_text.text
    arr = _paste_other_text(twin, d_text, base, s_text)
    p, sha = save_png(arr, tmp_path, "glyph.png")
    rep = validate(twin, path=p, sha=sha)
    assert not rep.passed, "validator accepted an image whose visible KPI no longer matches the text layer"


@pytest.mark.xfail(strict=True, reason="RED-TEAM B12 SUCCEEDED: text boxes are checked for overlap only in RenderMeta; "
                   "text pasted over other text in the PIXELS (meta untouched) is not detected")
def test_pixel_level_text_overlap_rejected(tmp_path):
    it = pick(clean_audit, n=1)[0]
    texts = [x for x in it[2].texts if x.role in ("kpi_value",)]
    a, b = texts[0], texts[1]
    arr = _paste_other_text(it, b, it, a)  # print the first KPI number on top of the second
    arr = arr.copy()
    p, sha = save_png(arr, tmp_path, "ov.png")
    assert not validate(it, path=p, sha=sha).passed
