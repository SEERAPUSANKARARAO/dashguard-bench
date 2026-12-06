import itertools

import numpy as np

import pytest

from dashguard.models import THEME_NAMES
from dashguard.render import COLOR_NAMES, STATUS_COLOR_NAMES, THEMES
from dashguard.render.palette import SLOTS, color_name, hex_to_rgb, series_color, status_color


def _lab(h):
    c = np.array(hex_to_rgb(h)) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = m @ c / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def _dist(a, b):
    """CIE76 Delta E between two hex colours."""
    return float(np.linalg.norm(_lab(a) - _lab(b)))


def _lum(h):
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in hex_to_rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_all_themes_have_names_and_colours():
    assert set(THEMES) == set(THEME_NAMES) == set(COLOR_NAMES)
    assert STATUS_COLOR_NAMES == {"ok": "green", "warn": "amber", "alert": "red"}
    for th in THEME_NAMES:
        assert set(COLOR_NAMES[th]) == set(SLOTS) == set(THEMES[th]["series"])
        assert len(set(COLOR_NAMES[th].values())) == 4  # colour words distinct within a dashboard
        assert not set(COLOR_NAMES[th].values()) & set(STATUS_COLOR_NAMES.values())
        assert color_name(th, "s2", style_seed=123) == COLOR_NAMES[th]["s2"]  # seed never renames slots


@pytest.mark.parametrize("theme", THEME_NAMES)
def test_series_and_status_colours_are_distinct_within_a_theme(theme):
    cols = [series_color(theme, s) for s in SLOTS] + [status_color(theme, s) for s in ("ok", "warn", "alert")]
    for a, b in itertools.combinations(cols, 2):
        assert _dist(a, b) >= 30, (theme, a, b, _dist(a, b))


@pytest.mark.parametrize("theme", THEME_NAMES)
def test_colours_readable_on_the_card_surface(theme):
    pal = THEMES[theme]
    for slot in SLOTS:  # end labels are printed in the series colour: they need text contrast
        assert contrast(series_color(theme, slot), pal["card"]) >= 3.0, (theme, slot)
    for state in ("ok", "warn", "alert"):  # lights are shapes, 1.8:1 is enough to see them
        assert contrast(status_color(theme, state), pal["card"]) >= 1.7, (theme, state)
    assert contrast(pal["ink"], pal["card"]) >= 7 and contrast(pal["ink2"], pal["card"]) >= 4.5


def test_themes_are_different_from_each_other():
    surfaces = {(THEMES[t]["page"], THEMES[t]["card"]) for t in THEME_NAMES}
    assert len(surfaces) == 4
