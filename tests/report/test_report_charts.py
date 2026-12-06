"""Charts: valid, accessible, deterministic, theme-aware inline SVG."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

import pytest

from dashguard.report import charts as C

E = lambda r, lo, hi: {"rate": r, "ci_low": lo, "ci_high": hi, "n": 10}  # noqa: E731


def make_all() -> dict[str, C.Chart]:
    return {
        "balance": C.chart_balance([("Fault", [("Value mismatch", 6), ("Legend swap", 4)]),
                                    ("Domain", [("Retail", 5), ("Ops", 5), ("Support", 3)]),
                                    ("Theme", [("Light", 7), ("Dark", 3)])], "balance"),
        "rates": C.chart_rates([("Schema", 1.0, "100%"), ("Pixel check", 0.8, "80%"), ("Not run", None, "n/a")], "rates"),
        "stacked": C.chart_stacked([("fake-alpha", {"a": 3, "b": 2}), ("fake-beta", {"a": 1, "b": 6})],
                                   [("a", "False alarm"), ("b", "Missed fault")], "stacked"),
        "dotci": C.chart_dotci(
            [{"title": "Audit", "series": [{"name": "alpha", "color": C.c("s1"), "marker": "o",
                                            "entries": [E(.8, .6, .9), E(.4, .2, .6)]},
                                           {"name": "beta", "color": C.c("s2"), "marker": "s", "entries": [E(.5, .3, .7), None]}]}],
            ["Value mismatch", "Legend swap"], "dotci", legend=[("alpha", "s1", "o"), ("beta", "s2", "s")]),
        "heatmap": C.chart_heatmap(["Value mismatch", "Clean"], ["alpha", "beta"],
                                   [[{"rate": 0.9, "n": 4}, {"rate": 0.1, "n": 4}], [None, {"rate": 0.5, "n": 2}]], "heatmap"),
        "lines": C.chart_lines(["1", "2", "3"], [
            {"name": "alpha", "color": C.c("s1"), "entries": [E(.9, .7, 1), E(.6, .4, .8), None], "emphasis": True},
            {"name": "beta", "color": C.c("s2"), "entries": [E(.5, .3, .7), E(.4, .2, .6), E(.3, .1, .5)]}], "lines"),
    }


@pytest.fixture(scope="module")
def charts():
    return make_all()


def test_sentinel_colours_do_not_collide():
    """Each drawing colour maps to exactly one theme variable (no two tokens share a light hex)."""
    lights: dict[str, str] = {}
    for sentinel, tok in C.TOKENS.items():
        assert sentinel == sentinel.lower() and re.fullmatch(r"#[0-9a-f]{6}", sentinel)
        lights.setdefault(sentinel, tok["var"])
    assert len(lights) == len(C.TOKENS)
    assert len({t["var"] for t in C.TOKENS.values()}) == len(C.TOKENS)  # variable names are unique too


def test_css_variables_define_light_and_dark():
    css = C.css_variables()
    for tok in C.TOKENS.values():
        assert f"{tok['var']}:{tok['light']};" in css and f"{tok['var']}:{tok['dark']};" in css
    assert "prefers-color-scheme: dark" in css and 'data-theme="dark"' in css and 'data-theme="light"' in css


def test_entity_colours_follow_entity_not_rank():
    a = C.entity_colors(["m2", "m1", "m3"])
    b = C.entity_colors(["m3", "m1"])  # fewer series (a filter): m1/m3 keep their position among sorted names
    assert a["m1"] == C.c("s1") and a["m2"] == C.c("s2") and a["m3"] == C.c("s3")
    assert b["m1"] == C.c("s1")
    many = C.entity_colors([f"m{i:02d}" for i in range(12)])
    assert len(set(list(many.values())[:8])) == 8 and set(list(many.values())[8:]) == {C.c("gray")}  # never cycled


@pytest.mark.parametrize("name", ["balance", "rates", "stacked", "dotci", "heatmap", "lines"])
def test_chart_is_valid_accessible_svg(charts, name):
    ch = charts[name]
    root = ET.fromstring(ch.svg)  # well-formed
    assert root.tag.endswith("svg") and root.get("role") == "img"
    assert root.get("aria-label") and root.get("viewBox")
    assert ch.alt and ch.name == name
    assert "<title>" in ch.svg


@pytest.mark.parametrize("name", ["balance", "rates", "stacked", "dotci", "heatmap", "lines"])
def test_chart_colours_are_theme_variables_with_light_fallback(charts, name):
    svg = charts[name].svg
    assert "var(--dg-" in svg
    bare = re.findall(r"(?<!, )#[0-9a-fA-F]{6}\b", svg)
    # every remaining hex is either a variable fallback (preceded by ", ") or pure black/white internals
    assert all(h.lower() in ("#000000", "#ffffff") for h in bare), bare[:5]
    assert "<script" not in svg and "http://www.w3.org/1999/xlink" in svg
    assert "<metadata" not in svg and "Date" not in svg


def test_charts_are_deterministic():
    a, b = make_all(), make_all()
    for k in a:
        assert a[k].svg == b[k].svg, k


def test_standalone_svg_defines_theme_variables(charts):
    s = charts["rates"].standalone()
    assert s.startswith("<?xml") and ET.fromstring(s.split("?>", 1)[1]) is not None
    assert "--dg-s1:" in s and "prefers-color-scheme" in s


def test_text_is_kept_as_text_for_accessibility(charts):
    svg = charts["rates"].svg
    assert "Pixel check" in svg and "Schema" in svg  # svg.fonttype=none: selectable, searchable text


def test_missing_rate_is_labelled_not_drawn_as_zero(charts):
    """A None rate is labelled n/a in the figure (the row is not silently dropped or drawn as 0%)."""
    svg = charts["rates"].svg
    assert "n/a" in svg
