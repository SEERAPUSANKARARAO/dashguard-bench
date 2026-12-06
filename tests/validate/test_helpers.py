"""Unit tests of the text-layer and pixel measurement helpers (on handmade input and on real renders)."""
from __future__ import annotations

import numpy as np
import pytest

from dashguard.models import RenderMeta, TextItem
from dashguard.render import render_dashboard
from dashguard.scenario import generate_spec
from dashguard.validate import _img, _measure as M, _text as X


# --------------------------------------------------------------------------- text helpers
def test_parse_num_and_pure():
    assert X.parse_num("Total: 113,778 USD") == 113778
    assert X.parse_num("-8.7% vs prior week") == -8.7
    assert X.parse_num("no digits") is None
    assert X.parse_pure("20,000") == 20000
    assert X.parse_pure("1.5") == 1.5
    assert X.parse_pure("22 Aug") is None and X.parse_pure("Harbor Mall") is None
    assert X.decimals("12.50") == 2 and X.decimals("1,250") == 0
    assert X.has_magnitude_suffix("1.2M") and not X.has_magnitude_suffix("1,200")


@pytest.mark.parametrize("text,hiw,warn,alert,probe,state", [
    ("green OK < 6% | amber WARN 6-9% | red ALERT > 9%", True, 6, 9, 7.5, "warn"),
    ("green OK < 6% | amber WARN 6-9% | red ALERT > 9%", True, 6, 9, 13.9, "alert"),
    ("green OK < 6% | amber WARN 6-9% | red ALERT > 9%", True, 6, 9, 1.6, "ok"),
    ("green OK > 75% | amber WARN 65-75% | red ALERT < 65%", False, 75, 65, 82.4, "ok"),
    ("green OK > 75% | amber WARN 65-75% | red ALERT < 65%", False, 75, 65, 69.9, "warn"),
    ("green OK > 14 days | amber WARN 7-14 days | red ALERT < 7 days", False, 14, 7, 4.1, "alert"),
])
def test_parse_rule(text, hiw, warn, alert, probe, state):
    r = X.parse_rule(text)
    assert r is not None and (r.higher_is_worse, r.warn, r.alert) == (hiw, warn, alert)
    assert r.state(probe) == state
    assert r.state(warn) is None  # a value on a threshold is ambiguous


def test_parse_rule_rejects_garbage():
    assert X.parse_rule("all fine") is None
    assert X.parse_rule("green OK < 6% | amber WARN 7-9% | red ALERT > 9%") is None  # thresholds disagree


def _ti(text, role, x0, y0, x1, y1, wid="w1"):
    return TextItem(text=text, widget_id=wid, role=role, bbox=(x0, y0, x1, y1))


def test_table_view_rebuilds_cells_by_position():
    items = [
        _ti("T", "title", 0, 0, 30, 12),
        _ti("Net sales (USD)", "table_header", 200, 30, 300, 42), _ti("Share (%)", "table_header", 330, 30, 400, 42),
        _ti("Grocery", "table_row_label", 10, 50, 60, 62), _ti("48,868", "table_cell", 255, 50, 300, 62),
        _ti("9.9", "table_cell", 379, 50, 400, 62),
        _ti("Total", "table_row_label", 10, 70, 40, 82), _ti("169,042", "table_cell", 240, 70, 300, 82),
        _ti("11.4", "table_cell", 372, 70, 400, 82),
    ]
    meta = RenderMeta(spec_id="s", spec_pixel_hash="h", image_sha256="x", width=500, height=100, texts=items)
    tv = X.table_view(X.TextLayer(meta), "w1")
    assert tv.total_row == 1
    assert tv.col_index("net sales (usd)") == [0] and tv.row_index("Grocery") == [0]
    assert tv.value(0, 0) == 48868 and tv.value(1, 1) == 11.4 and tv.value(1, 0) == 169042
    assert tv.column(0) == [48868]


# --------------------------------------------------------------------------- pixel helpers
def test_runs_erode_components():
    m = np.array([0, 1, 1, 0, 0, 1, 1, 1, 0], dtype=bool)
    assert _img.runs(m) == [(1, 3), (5, 8)]
    blob = np.zeros((12, 12), dtype=bool)
    blob[3:9, 3:9] = True
    blob[5, 9:12] = True  # a thin line leaving the blob
    core = _img.erode(blob, 4)
    comps = _img.components(core)
    assert len(comps) == 1 and core.sum() == 9  # 3x3 core; the 1px line is gone
    assert _img.erode(np.ones((2, 2), dtype=bool), 4).sum() == 0


def test_ink_colour_and_contrast():
    a = np.full((20, 40, 3), 255, dtype=np.uint8)
    a[5:15, 10:30] = (200, 30, 30)
    ink, bg, cov = _img.ink_colour(a, (8, 3, 32, 17))
    assert ink == (200, 30, 30) and bg == (255, 255, 255) and cov > 0.3
    assert _img.ink_colour(np.full((10, 10, 3), 7, np.uint8), (0, 0, 10, 10))[2] == 0.0
    assert _img.contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21.0)
    assert _img.contrast_ratio((10, 10, 10), (10, 10, 10)) == pytest.approx(1.0)


def test_mode_colour_and_l1():
    a = np.zeros((4, 4, 3), dtype=np.uint8)
    a[0, 0] = (9, 9, 9)
    assert _img.mode_colour(a) == (0, 0, 0)
    assert _img.l1(a, (0, 0, 0))[0, 0] == 27 and _img.l1(a, (0, 0, 0))[1, 1] == 0


# --------------------------------------------------------------------------- measurements on real renders
@pytest.fixture(scope="module")
def render3(tmp_path_factory):
    spec = generate_spec(7, "manufacturing", 3, "dark")
    p = tmp_path_factory.mktemp("r3") / "x.png"
    meta = render_dashboard(spec, p)
    return spec, meta, _img.load_rgb(p), X.TextLayer(meta)


def test_axis_calibration_matches_renderer_hint(render3):
    spec, meta, arr, tl = render3
    n = 0
    for ax in meta.axes:
        cal = M.calibrate_axis(tl, ax.widget_id)
        assert cal is not None and cal.resid < 0.6
        assert abs(cal.row_of(ax.v_min) - ax.px_at_min) < 1.0
        assert abs(cal.row_of(ax.v_max) - ax.px_at_max) < 1.5
        n += 1
    assert n >= 2


def test_bar_heights_measured_from_pixels(render3):
    spec, meta, arr, tl = render3
    seen = 0
    for w in spec.widgets:
        if w.kind != "bar":
            continue
        bm = M.measure_bar_chart(arr, tl, w.id)
        assert bm is not None and bm.baseline_drawn and not bm.problems
        assert [b.category for b in bm.bars] == w.categories
        for b, v in zip(bm.bars, w.drawn_values):
            assert abs(b.value - v) * bm.axis.px_per_unit <= 1.0  # within one pixel
        seen += 1
    assert seen >= 1


def test_line_points_and_end_label_colours(render3):
    spec, meta, arr, tl = render3
    for w in spec.widgets:
        if w.kind != "line":
            continue
        lm = M.measure_line_chart(arr, tl, w.id)
        assert lm is not None and set(lm.points) == {s.name for s in w.series}
        for s in w.series:
            assert lm.series_word[s.name] in ("blue", "orange", "pink", "cyan")
            for p, v in zip(lm.points[s.name], s.drawn_values):
                assert p is not None
                if not p.estimated and p.area >= 36:
                    assert abs(p.value - v) <= 0.01 * (w.y_max - w.y_min)
        words = [lm.series_word[s.name] for s in w.series]
        assert len(set(words)) == len(words)


def test_light_and_swatch_colour_classification(render3):
    spec, meta, arr, tl = render3
    assert meta.lights and meta.swatches
    for lb in meta.lights:
        st, d = M.status_state(M.light_colour(arr, lb.bbox))
        assert st == lb.drawn_state and d < 10
    for sw in meta.swatches:
        word, d = M.series_colour_name(M.swatch_colour(arr, sw.bbox))
        assert word in ("blue", "orange", "pink", "cyan") and d < 10


def test_panel_emptiness(render3, tmp_path):
    spec, meta, arr, tl = render3
    full = [M.panel_is_empty(arr, tl, w.id) for w in spec.widgets]
    assert all(f is not None and f > 0.02 for f in full)
    s2 = spec.model_copy(deep=True)
    s2.widgets[3].blank = True
    meta2 = render_dashboard(s2, tmp_path / "b.png")
    arr2, tl2 = _img.load_rgb(tmp_path / "b.png"), X.TextLayer(meta2)
    assert M.panel_is_empty(arr2, tl2, s2.widgets[3].id) <= 0.002
    assert M.panel_is_empty(arr2, tl2, s2.widgets[0].id) > 0.02
