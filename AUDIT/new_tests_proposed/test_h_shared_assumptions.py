"""Shared-assumption probes between generator and 'independent' validator.

H1 (palette): the validator classifies light/swatch colours against dashguard.render.palette (the renderer's own table).
    If a palette bug draws 'OK' lights red (and 'ALERT' green) in every theme, validator and renderer agree and the task passes
    although the picture contradicts the printed rule text ('green OK ...'). A human reviewer would catch it, the validator cannot.
Run in a subprocess so that the monkeypatch happens BEFORE dashguard.validate imports its module-level colour tables.
"""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap

import pytest

SCRIPT = textwrap.dedent('''
    import os, sys, tempfile, pathlib
    import dashguard.render.palette as P
    for th in P.THEMES.values():                       # the "bug": ok and alert colours swapped in EVERY theme
        st = th["status"]; st["ok"], st["alert"] = st["alert"], st["ok"]
    from dashguard.validate import load_items, validate_task
    from dashguard.render import render_dashboard
    ds = os.environ.get("DASHGUARD_DATASET", "runs/full/dataset")
    items = [i for i in load_items(ds) if i[0].family == "audit" and i[0].fault is None and i[2].lights]
    it = next(i for i in items if any(l.drawn_state != "warn" for l in i[2].lights))
    t, spec, meta, path = it
    tmp = pathlib.Path(tempfile.mkdtemp()) / "p.png"
    meta2 = render_dashboard(spec, tmp)               # renderer now draws OK=red, ALERT=green
    rep = validate_task(t, spec, meta2, tmp, t.fault)
    print("PASSED" if rep.passed else "REJECTED:" + ",".join(c.name for c in rep.checks if not c.passed and c.severity == "error"))
''')


@pytest.mark.xfail(strict=True, reason="RED-TEAM H1 SUCCEEDED: validator and renderer share the palette table (THEMES), so a consistent palette bug "
                   "(OK=red, ALERT=green) is invisible to the 'independent' re-derivation")
def test_swapped_status_palette_is_caught_by_validator():
    if not os.path.isdir(os.environ.get("DASHGUARD_DATASET", "runs/full/dataset")):
        pytest.skip("dataset missing")
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([os.getcwd(), os.environ.get("PYTHONPATH", "")]))
    out = subprocess.run([sys.executable, "-c", SCRIPT], capture_output=True, text=True, env=env, timeout=300)
    assert out.returncode == 0, out.stderr[-400:]
    assert out.stdout.strip().startswith("REJECTED"), out.stdout
