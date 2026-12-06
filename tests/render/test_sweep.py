"""Sweep over real generated specs (scenario module): legibility invariants must hold for all of them."""
import itertools

import pytest

from dashguard.models import DOMAINS, THEME_NAMES, BarChart
from dashguard.render import render_dashboard
from test_meta import expected_texts, norm

scenario = pytest.importorskip("dashguard.scenario")


def _specs():
    """60 specs: every domain x complexity x theme (36) plus 24 extra seeds with font scale / style seed."""
    out = []
    for i, (dom, cx, th) in enumerate(itertools.product(DOMAINS, (1, 2, 3), THEME_NAMES)):
        out.append(scenario.generate_spec(100 + i, dom, cx, th))
    for k in range(24):
        spec = scenario.generate_spec(300 + k, DOMAINS[k % 3], 1 + k % 3, THEME_NAMES[(k // 3) % 4])
        spec.theme.font_scale = (0.9, 1.0, 1.1, 1.2)[k % 4]
        spec.theme.style_seed = k + 1
        out.append(spec)
    return out


@pytest.fixture(scope="module")
def sweep(tmp_path_factory):
    out = tmp_path_factory.mktemp("sweep")
    return [(s, render_dashboard(s, out / f"{s.spec_id}.png")) for s in _specs()]


def test_sweep_no_overlap_nothing_outside_canvas_or_panel(sweep):
    assert len(sweep) == 60
    for spec, meta in sweep:
        boxes = {b.widget_id: b.bbox for b in meta.widgets}
        ts = meta.texts
        for i, a in enumerate(ts):
            x0, y0, x1, y1 = a.bbox
            assert 0 <= x0 < x1 <= meta.width and 0 <= y0 < y1 <= meta.height, (spec.spec_id, a.text)
            assert y1 - y0 >= 11, (spec.spec_id, a.text)
            if a.widget_id is not None:
                bx0, by0, bx1, by1 = boxes[a.widget_id]
                assert bx0 <= x0 and by0 <= y0 and x1 <= bx1 and y1 <= by1, (spec.spec_id, a.widget_id, a.text)
            for b in ts[i + 1:]:
                ox = min(x1, b.bbox[2]) - max(x0, b.bbox[0])
                oy = min(y1, b.bbox[3]) - max(y0, b.bbox[1])
                assert not (ox > 0.5 and oy > 0.5), (spec.spec_id, a.text, b.text)


def test_sweep_all_spec_text_printed_untruncated(sweep):
    for spec, meta in sweep:
        have = {}
        for t in meta.texts:
            have.setdefault(t.widget_id, set()).add(norm(t.text))
        assert {norm(spec.title)} <= have[None]
        for w in spec.widgets:
            assert expected_texts(w) <= have[w.id], (spec.spec_id, w.id, expected_texts(w) - have[w.id])
            if w.kind == "kpi" and w.unit.strip() and w.unit.strip() not in w.printed_text:
                assert w.unit.strip() in have[w.id], (spec.spec_id, w.id, "unit not drawn")


def test_sweep_bars_consistent_with_calibration(sweep):
    n = 0
    for spec, meta in sweep:
        axes = {a.widget_id: a for a in meta.axes}
        for w in spec.widgets:
            if not isinstance(w, BarChart) or w.blank:
                continue
            ax = axes[w.id]
            ppu = abs(ax.px_at_max - ax.px_at_min) / ax.v_max
            for b in (b for b in meta.bars if b.widget_id == w.id):
                edge = b.bbox[2] if w.horizontal else b.bbox[1]
                v = (edge - ax.px_at_min) / (ax.px_at_max - ax.px_at_min) * ax.v_max
                assert abs(v - w.drawn_values[b.index]) * ppu <= 1.5, (spec.spec_id, w.id, b.index)
                n += 1
    assert n > 100
