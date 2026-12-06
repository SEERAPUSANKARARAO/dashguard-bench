"""Meta completeness, legibility and geometry consistency (text layer, boxes, axis calibration)."""
import numpy as np

from dashguard.models import (BarChart, KpiCard, LineChart, StatusPanel, TableWidget)
from dashguard.render.painter import MIN_PX
from dashguard.render.layout import tick_strings


def norm(s: str) -> str:
    return " ".join(s.split())


def expected_texts(w) -> set[str]:
    """Every string the spec asks a widget to print (the text layer must contain all of them)."""
    out = {w.title}
    if isinstance(w, KpiCard):
        out |= {w.printed_text, w.caption, w.delta_text or ""}
    elif isinstance(w, BarChart):
        out |= set(w.categories) | {w.annotation_text or ""}
        if w.show_value_labels:
            out |= set(w.printed_labels)
    elif isinstance(w, LineChart):
        out |= set(w.x_labels) | {e.name for e in w.legend} | {w.annotation_text or ""}
        if w.end_labels:
            out |= {s.name for s in w.series}
    elif isinstance(w, TableWidget):
        out |= set(w.columns) | set(w.row_labels) | {c for row in w.cells for c in row}
    elif isinstance(w, StatusPanel):
        out |= {i.name for i in w.items} | {w.rule_text}
    return {norm(s) for s in out if s}


def test_all_spec_text_is_in_text_layer_and_nothing_else(rendered):
    free_roles = {"tick", "axis_title", "status_value"}  # derived by the renderer (ticks, units, values)
    for r in rendered.values():
        spec, texts = r.spec, r.meta.texts
        by_widget = {}
        for t in texts:
            by_widget.setdefault(t.widget_id, []).append(t)
        header = {norm(t.text) for t in by_widget.get(None, [])}
        assert header == {norm(spec.title)} | ({norm(spec.subtitle)} if spec.subtitle else set()), r.name
        for w in spec.widgets:
            have = {norm(t.text) for t in by_widget.get(w.id, [])}
            if w.blank:
                assert {t.role for t in by_widget.get(w.id, [])} == {"title"}, r.name
                assert have == {norm(w.title)}
                continue
            want = expected_texts(w)
            assert want <= have, (r.name, w.id, want - have)  # no truncation, nothing dropped
            stray = {norm(t.text) for t in by_widget.get(w.id, []) if t.role not in free_roles} - want
            if isinstance(w, KpiCard):
                stray -= {w.unit.strip()}
            assert not stray, (r.name, w.id, stray)


def test_tick_labels_match_spec_ticks(rendered):
    for r in rendered.values():
        for w in r.spec.widgets:
            if w.blank or not isinstance(w, (BarChart, LineChart)):
                continue
            lo = 0.0 if isinstance(w, BarChart) else w.y_min
            ticks = [t for t in w.y_ticks if lo <= t <= w.y_max]
            have = {t.text for t in r.meta.texts if t.widget_id == w.id and t.role == "tick"}
            assert set(tick_strings(ticks)) <= have, (r.name, w.id)


def test_text_inside_canvas_and_panel_and_legible(rendered):
    for r in rendered.values():
        boxes = {b.widget_id: b.bbox for b in r.meta.widgets}
        assert {w.id for w in r.spec.widgets} == set(boxes)
        for t in r.meta.texts:
            x0, y0, x1, y1 = t.bbox
            assert 0 <= x0 < x1 <= r.meta.width and 0 <= y0 < y1 <= r.meta.height, (r.name, t)
            assert y1 - y0 >= MIN_PX - 0.5, (r.name, t)  # box height >= font size >= 11.5 px
            if t.widget_id is not None:
                bx0, by0, bx1, by1 = boxes[t.widget_id]
                assert bx0 <= x0 and by0 <= y0 and x1 <= bx1 and y1 <= by1, (r.name, t, boxes[t.widget_id])


def test_header_texts_inside_band(rendered):
    for r in rendered.values():
        top = min(b.bbox[1] for b in r.meta.widgets)
        for t in r.meta.texts:
            if t.widget_id is None:
                assert t.bbox[3] < top, (r.name, t)


def test_no_text_text_overlap(rendered):
    for r in rendered.values():
        ts = r.meta.texts
        for i in range(len(ts)):
            a = ts[i].bbox
            for j in range(i + 1, len(ts)):
                b = ts[j].bbox
                ox = min(a[2], b[2]) - max(a[0], b[0])
                oy = min(a[3], b[3]) - max(a[1], b[1])
                assert not (ox > 0.5 and oy > 0.5), (r.name, ts[i].text, ts[j].text)


def test_widget_boxes_follow_grid_without_overlap(rendered):
    for r in rendered.values():
        bs = r.meta.widgets
        for i, a in enumerate(bs):
            assert 0 <= a.bbox[0] < a.bbox[2] <= r.meta.width and 0 <= a.bbox[1] < a.bbox[3] <= r.meta.height
            for b in bs[i + 1:]:
                ox = min(a.bbox[2], b.bbox[2]) - max(a.bbox[0], b.bbox[0])
                oy = min(a.bbox[3], b.bbox[3]) - max(a.bbox[1], b.bbox[1])
                assert not (ox > 0 and oy > 0), (r.name, a.widget_id, b.widget_id)
        for w in r.spec.widgets:
            wb = next(b for b in bs if b.widget_id == w.id)
            has_plot = isinstance(w, (BarChart, LineChart)) and not w.blank
            assert (wb.plot_bbox is not None) == has_plot


def _value_from_px(ax, px: float) -> float:
    return ax.v_min + (px - ax.px_at_min) / (ax.px_at_max - ax.px_at_min) * (ax.v_max - ax.v_min)


def test_bar_boxes_consistent_with_axis_calibration(rendered):
    n_checked = 0
    for r in rendered.values():
        axes = {a.widget_id: a for a in r.meta.axes}
        for w in r.spec.widgets:
            if not isinstance(w, BarChart) or w.blank:
                continue
            ax = axes[w.id]
            assert ax.horizontal == w.horizontal and ax.v_min == 0 and ax.v_max == w.y_max
            bars = [b for b in r.meta.bars if b.widget_id == w.id]
            assert [b.index for b in bars] == list(range(len(w.categories)))
            px_per_unit = abs(ax.px_at_max - ax.px_at_min) / (ax.v_max - ax.v_min)
            for b in bars:
                if not 0 <= b.drawn_value <= w.y_max:  # out-of-axis bars are clamped to the plot
                    continue
                x0, y0, x1, y1 = b.bbox
                far = (x1 if w.horizontal else y0)  # the value end of the bar
                v = _value_from_px(ax, far)
                assert abs(v - w.drawn_values[b.index]) * px_per_unit <= 1.5, (r.name, w.id, b.index, v)
                assert b.drawn_value == w.drawn_values[b.index] and b.category == w.categories[b.index]
                n_checked += 1
    assert n_checked > 50


def test_bars_pixels_match_drawn_values(rendered):
    """Measure the bar extent from the PNG (independent of the bbox) and compare with the spec."""
    for r in rendered.values():
        axes = {a.widget_id: a for a in r.meta.axes}
        for w in r.spec.widgets:
            if not isinstance(w, BarChart) or w.blank:
                continue
            ax = axes[w.id]
            px_per_unit = abs(ax.px_at_max - ax.px_at_min) / ax.v_max
            for b in (b for b in r.meta.bars if b.widget_id == w.id):
                if not 0 < b.drawn_value <= w.y_max:
                    continue
                col = np.array(b.color_rgb)
                x0, y0, x1, y1 = (int(round(v)) for v in b.bbox)
                if w.horizontal:
                    row = r.img[(y0 + y1) // 2, int(ax.px_at_min) + 2: int(ax.px_at_max) + 1]
                    hit = np.flatnonzero((row == col).all(axis=1))
                    edge = int(ax.px_at_min) + 2 + hit.max() + 1
                    v = (edge - ax.px_at_min) / px_per_unit
                else:
                    colpix = r.img[int(ax.px_at_max) - 2: int(ax.px_at_min), (x0 + x1) // 2]
                    hit = np.flatnonzero((colpix == col).all(axis=1))
                    edge = int(ax.px_at_max) - 2 + hit.min()
                    v = (ax.px_at_min - edge) / px_per_unit
                assert abs(v - b.drawn_value) * px_per_unit <= 1.5, (r.name, w.id, b.index, v, b.drawn_value)


def test_line_points_and_calibration(rendered):
    for r in rendered.values():
        axes = {a.widget_id: a for a in r.meta.axes}
        for w in r.spec.widgets:
            if not isinstance(w, LineChart) or w.blank:
                continue
            ax = axes[w.id]
            pts = [p for p in r.meta.line_points if p.widget_id == w.id]
            assert len(pts) == sum(min(len(s.drawn_values), len(w.x_labels)) for s in w.series)
            for p in pts:
                assert abs(_value_from_px(ax, p.xy[1]) - p.drawn_value) < 1e-6
                x, y = int(round(p.xy[0])), int(round(p.xy[1]))
                crowded = any(q.series != p.series and np.hypot(q.xy[0] - p.xy[0], q.xy[1] - p.xy[1]) < 12
                              for q in pts)
                if not crowded:  # markers of different series may legitimately overlap
                    assert tuple(r.img[y, x]) == p.color_rgb, (r.name, p.series, p.index)  # marker centre


def test_font_scale_changes_text_size(rendered):
    def mean_h(name):
        return np.mean([t.bbox[3] - t.bbox[1] for t in rendered[name].meta.texts if t.role == "tick"])

    assert mean_h("dense8_dark_fs12") > mean_h("dense8_light") > mean_h("dense8_contrast_fs09") - 0.01


def test_style_seed_changes_look_not_text(rendered):
    a, b = rendered["std_warm"], rendered["std_warm_seed11"]
    assert a.meta.image_sha256 != b.meta.image_sha256
    assert sorted(t.text for t in a.meta.texts) == sorted(t.text for t in b.meta.texts)


def test_robustness_edge_specs(tmp_path):
    from dashguard.render import render_dashboard
    from render_fixtures import edge_cases

    meta = render_dashboard(edge_cases(), tmp_path / "edge.png")
    ts = meta.texts
    for i in range(len(ts)):
        for j in range(i + 1, len(ts)):
            a, bb = ts[i].bbox, ts[j].bbox
            assert not (min(a[2], bb[2]) - max(a[0], bb[0]) > 0.5 and min(a[3], bb[3]) - max(a[1], bb[1]) > 0.5), \
                (ts[i].text, ts[j].text)
    for t in ts:
        assert 0 <= t.bbox[0] and t.bbox[2] <= meta.width and 0 <= t.bbox[1] and t.bbox[3] <= meta.height


def test_text_boxes_enclose_the_drawn_ink(rendered):
    """Image-coordinate sanity: every TextItem bbox contains text ink and the ink lies inside it."""
    for name in ("std_light", "std_dark", "dense8_dark_fs12", "long_titles"):
        r = rendered[name]
        for t in r.meta.texts:
            x0, y0, x1, y1 = (int(round(v)) for v in t.bbox)
            patch = r.img[y0:y1, x0:x1].astype(int)
            bg = np.unique(patch.reshape(-1, 3), axis=0, return_counts=True)
            bg_col = bg[0][bg[1].argmax()]
            ink = (np.abs(patch - bg_col).sum(axis=2) > 90)
            assert ink.sum() >= 4, (name, t.text, "no ink inside bbox")
            if t.role in ("header", "title"):  # nothing but background just outside the left/right edge
                for xx in (x0 - 3, x1 + 2):
                    col = r.img[y0 + 3: y1 - 3, xx].astype(int)
                    assert (np.abs(col - bg_col).sum(axis=1) <= 90).mean() > 0.8, (name, t.text)
