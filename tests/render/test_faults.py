"""The renderer must reproduce faults faithfully and never repair them."""
import numpy as np

from dashguard.models import StatusPanel, derive_state
from dashguard.render.palette import hex_to_rgb, series_color, status_color


def _texts(r, wid, role=None):
    return [t for t in r.meta.texts if t.widget_id == wid and (role is None or t.role == role)]


def test_blank_panel_draws_frame_and_title_only(rendered):
    for name, wid in (("fault_blank_bar", "bar1"), ("fault_blank_line", "line1"), ("fault_blank_table", "tbl1")):
        r = rendered[name]
        assert [t.role for t in _texts(r, wid)] == ["title"]
        assert not [b for b in r.meta.bars if b.widget_id == wid]
        assert not [a for a in r.meta.axes if a.widget_id == wid]
        assert not [p for p in r.meta.line_points if p.widget_id == wid]
        assert not [s for s in r.meta.swatches + r.meta.end_label_colors if s.widget_id == wid]
        wb = next(b for b in r.meta.widgets if b.widget_id == wid)
        assert wb.plot_bbox is None
        # pixels: below the title row the panel interior is one flat colour (frame + card fill only)
        x0, y0, x1, y1 = (int(v) for v in wb.bbox)
        title = _texts(r, wid)[0].bbox
        inner = r.img[int(title[3]) + 6: y1 - 6, x0 + 6: x1 - 6]
        assert len(np.unique(inner.reshape(-1, 3), axis=0)) == 1, name
    # sibling widgets of the blank one are still drawn
    assert rendered["fault_blank_bar"].meta.lights and rendered["fault_blank_bar"].meta.line_points


def test_label_geometry_mismatch_is_reproduced(rendered):
    r = rendered["fault_label_geometry"]
    w = r.spec.widget("bar1")
    assert w.printed_labels[2] == "960" and w.drawn_values[2] == 600.0
    label = [t.text for t in _texts(r, "bar1", "bar_label")]
    assert label[2] == "960"  # label from printed_labels...
    ax = next(a for a in r.meta.axes if a.widget_id == "bar1")
    bar = next(b for b in r.meta.bars if b.index == 2)
    v = (bar.bbox[3] - bar.bbox[1]) / (ax.px_at_min - ax.px_at_max) * ax.v_max
    assert abs(v - 600.0) < 8  # ...bar height from drawn_values (not repaired to 960)
    rh = rendered["fault_label_geometry_h"]
    lab = [t.text for t in _texts(rh, "bar1", "bar_label")]
    assert lab[3] == "675"
    hb = next(b for b in rh.meta.bars if b.index == 3)
    axh = next(a for a in rh.meta.axes if a.widget_id == "bar1")
    assert axh.horizontal
    vh = (hb.bbox[2] - hb.bbox[0]) / (axh.px_at_max - axh.px_at_min) * axh.v_max
    assert abs(vh - 1475.0) < 8


def test_no_value_text_when_labels_hidden(tmp_path):
    from dashguard.render import render_dashboard
    from render_fixtures import standard

    spec = standard("nolabels")
    spec.widget("bar1").show_value_labels = False
    meta = render_dashboard(spec, tmp_path / "x.png")
    assert not [t for t in meta.texts if t.role == "bar_label"]
    assert len(meta.bars) == 5  # bars still drawn


def _core_colour(img, bbox):
    x0, y0, x1, y1 = (int(round(v)) for v in bbox)
    return tuple(img[(y0 + y1) // 2, (x0 + x1) // 2])


def test_legend_swap_swatches_differ_from_series_colours(rendered):
    r = rendered["fault_legend_swap"]
    w = r.spec.widget("line1")
    th = r.spec.theme.name
    sw = {s.name: s for s in r.meta.swatches if s.widget_id == "line1"}
    ends = {s.name: s for s in r.meta.end_label_colors if s.widget_id == "line1"}
    assert [s.name for s in r.meta.swatches] == [e.name for e in w.legend]  # legend order kept
    for e, s in zip(w.legend, w.series):
        assert sw[e.name].color_rgb == hex_to_rgb(series_color(th, e.color_key))  # swatch <- legend
        assert ends[s.name].color_rgb == hex_to_rgb(series_color(th, s.color_key))  # end label <- series
        assert tuple(r.img[int((sw[e.name].bbox[1] + sw[e.name].bbox[3]) / 2),
                           int((sw[e.name].bbox[0] + sw[e.name].bbox[2]) / 2)]) == sw[e.name].color_rgb
    assert sw["Plant North"].color_rgb != ends["Plant North"].color_rgb  # the swap is visible
    assert sw["Plant North"].color_rgb == ends["Plant South"].color_rgb
    # line points use the series colour, not the swapped legend colour
    p = next(p for p in r.meta.line_points if p.series == "Plant North")
    assert p.color_rgb == hex_to_rgb(series_color(th, "s1"))


def test_clean_line_chart_legend_matches_end_labels(rendered):
    r = rendered["std_dark"]
    sw = {s.name: s.color_rgb for s in r.meta.swatches}
    ends = {s.name: s.color_rgb for s in r.meta.end_label_colors}
    assert sw == ends and len(sw) == 3


def test_end_label_pixels_carry_series_colour(rendered):
    for name in ("std_light", "std_dark", "std_contrast", "std_warm", "dense8_light"):
        r = rendered[name]
        for s in r.meta.end_label_colors:
            x0, y0, x1, y1 = (int(round(v)) for v in s.bbox)
            px = r.img[y0:y1, x0:x1].reshape(-1, 3)
            assert (px == np.array(s.color_rgb)).all(axis=1).sum() > 15, (name, s.name)


def test_wrong_light_colour_drawn_from_drawn_state(rendered):
    r = rendered["fault_wrong_light"]
    w = r.spec.widget("st1")
    assert w.items[2].drawn_state != w.items[2].true_state == derive_state(w.items[2])
    th = r.spec.theme.name
    for it, lb in zip(w.items, r.meta.lights):
        assert lb.item == it.name and lb.drawn_state == it.drawn_state
        assert lb.color_rgb == hex_to_rgb(status_color(th, it.drawn_state))
        assert _core_colour(r.img, lb.bbox) == lb.color_rgb  # pixels agree with the metadata
    assert r.meta.lights[2].color_rgb != hex_to_rgb(status_color(th, w.items[2].true_state))


def test_status_state_is_never_printed_as_text(rendered):
    for r in rendered.values():
        for w in r.spec.widgets:
            if not isinstance(w, StatusPanel) or w.blank:
                continue
            for t in _texts(r, w.id):
                if t.role == "rule":
                    continue
                assert not {"ok", "warn", "alert", "green", "amber", "red"} & set(t.text.lower().replace("%", " ").split()), t
            assert len([t for t in _texts(r, w.id) if t.role == "status_name"]) == len(w.items)


def test_light_shapes_distinguish_states(rendered):
    r = rendered["std_light"]
    areas = {}
    for lb in r.meta.lights:
        x0, y0, x1, y1 = (int(round(v)) for v in lb.bbox)
        patch = r.img[y0:y1, x0:x1].reshape(-1, 3)
        areas[lb.drawn_state] = (patch == np.array(lb.color_rgb)).all(axis=1).sum()
    assert areas["ok"] > areas["warn"] and areas["ok"] > areas["alert"]  # circle fills the box most
