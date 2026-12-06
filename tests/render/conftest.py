import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

HERE = Path(__file__).resolve().parent
for p in (HERE.parents[1], HERE):  # repo root (dashguard package) and this folder (render_fixtures)
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from dashguard.render import render_dashboard  # noqa: E402
from render_fixtures import edge_cases, variants  # noqa: E402


class Rendered:
    def __init__(self, name, spec, meta, path):
        self.name, self.spec, self.meta, self.path = name, spec, meta, path
        self._img = None

    @property
    def img(self) -> np.ndarray:
        if self._img is None:
            self._img = np.asarray(Image.open(self.path).convert("RGB"))
        return self._img


@pytest.fixture(scope="session")
def rendered(tmp_path_factory) -> dict:
    """Every fixture spec rendered once per test session."""
    out = tmp_path_factory.mktemp("render")
    res = {}
    for name, spec in {**variants(), "edge_cases": edge_cases()}.items():
        path = out / f"{name}.png"
        res[name] = Rendered(name, spec, render_dashboard(spec, path), path)
    return res
