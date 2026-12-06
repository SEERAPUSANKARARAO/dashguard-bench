"""Render every fixture to a gallery folder so the PNGs can be inspected by eye.

Usage: python3 tests/render/make_gallery.py [out_dir] [name_substring ...]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))

from dashguard.render import render_dashboard  # noqa: E402
from render_fixtures import edge_cases, variants  # noqa: E402

DEFAULT_OUT = "/tmp/claude-679843673/s/798929582468/scratchpad/render_gallery"


def main(argv: list[str]) -> None:
    out = Path(argv[0]) if argv else Path(DEFAULT_OUT)
    only = argv[1:]
    out.mkdir(parents=True, exist_ok=True)
    for name, spec in {**variants(), "edge_cases": edge_cases()}.items():
        if only and not any(o in name for o in only):
            continue
        t0 = time.time()
        meta = render_dashboard(spec, out / f"{name}.png")
        print(f"{name:28s} {time.time() - t0:5.2f}s  texts={len(meta.texts):3d} bars={len(meta.bars):2d} "
              f"lights={len(meta.lights)} sha={meta.image_sha256[:10]}")


if __name__ == "__main__":
    main(sys.argv[1:])
