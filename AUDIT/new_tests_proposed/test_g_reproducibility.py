"""GROUP G: reproducibility under a different PYTHONHASHSEED, cwd, TZ, locale and worker count (smoke-size build, ~20 s each)."""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path


def tree(root: Path) -> dict:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}


def build(out: Path, cwd: Path, env_extra: dict, workers: int):
    cwd.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, **env_extra)
    env["PYTHONPATH"] = os.pathsep.join([os.getcwd(), env.get("PYTHONPATH", "")])
    p = subprocess.run([sys.executable, "-m", "dashguard", "build", "--smoke", "--out", str(out), "--workers", str(workers)],
                       cwd=cwd, env=env, capture_output=True, text=True, timeout=600)
    assert p.returncode == 0, p.stderr[-500:]
    return tree(out / "dataset")


def test_smoke_build_is_byte_identical_across_hashseed_cwd_tz_locale_workers(tmp_path):
    a = build(tmp_path / "A", tmp_path / "cwdA", dict(PYTHONHASHSEED="0", TZ="UTC", LC_ALL="C.UTF-8"), 1)
    b = build(tmp_path / "B", tmp_path / "cwdB", dict(PYTHONHASHSEED="987", TZ="Pacific/Kiritimati", LC_ALL="en_AU.utf8", LANG="en_AU.utf8"), 3)
    assert set(a) == set(b)
    diff = [k for k in a if a[k] != b[k]]
    assert not diff, diff[:5]
