"""validate_task never raises, is deterministic and fast; garbage in -> a failed report, not an exception."""
from __future__ import annotations

import json
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from dashguard.models import RenderMeta, ValidationReport
from dashguard.validate import validate_task


def _item(sample, pt=None):
    for it in sample.items:
        t = it[0]
        if pt is None and t.family == "audit" and t.fault is not None:
            return it
        if pt and t.probe_type == pt:
            return it
    raise AssertionError("no item")


def _ok(rep):
    assert isinstance(rep, ValidationReport)
    json.loads(rep.model_dump_json())  # serialisable
    return rep


def test_missing_image_file(sample, tmp_path):
    t, spec, meta, png = _item(sample)
    rep = _ok(validate_task(t, spec, meta, tmp_path / "nope.png", t.fault))
    assert not rep.passed and "image_integrity" in {c.name for c in rep.checks if not c.passed}


@pytest.mark.parametrize("blob", [b"", b"not a png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 64, bytes(range(256)) * 40])
def test_garbage_image_bytes(sample, tmp_path, blob):
    t, spec, meta, png = _item(sample)
    p = tmp_path / "g.png"
    p.write_bytes(blob)
    rep = _ok(validate_task(t, spec, meta, p, t.fault))
    assert not rep.passed


def test_truncated_png_and_wrong_size(sample, tmp_path):
    t, spec, meta, png = _item(sample)
    data = Path(png).read_bytes()
    p = tmp_path / "trunc.png"
    p.write_bytes(data[: len(data) // 2])
    assert not _ok(validate_task(t, spec, meta, p, t.fault)).passed
    q = tmp_path / "small.png"
    Image.new("RGB", (40, 30), (255, 255, 255)).save(q)
    assert not _ok(validate_task(t, spec, meta, q, t.fault)).passed
    g = tmp_path / "gray.png"  # a different mode must be handled, not crash
    Image.new("L", (meta.width, meta.height), 255).save(g)
    assert not _ok(validate_task(t, spec, meta, g, t.fault)).passed


def test_blank_white_image_of_the_right_size(sample, tmp_path):
    for it in (_item(sample), _item(sample, "bar_argmax"), _item(sample, "table_lookup")):
        t, spec, meta, png = it
        p = tmp_path / f"w_{t.probe_type}.png"
        Image.new("RGB", (meta.width, meta.height), (255, 255, 255)).save(p)
        assert not _ok(validate_task(t, spec, meta, p, t.fault)).passed


def test_garbage_objects(sample):
    t, spec, meta, png = _item(sample)
    for args in [(None, None, None, None, None), (t, None, meta, png, None), (t, spec, None, png, None),
                 (t, spec, meta, None, None), (t, spec, meta, 12345, None), ("x", "y", "z", "w", "v"),
                 (SimpleNamespace(), spec, meta, png, None), (t, spec, meta, png, "not a fault"),
                 (t, spec, meta, [png], None), (object(), object(), object(), object(), object())]:
        rep = _ok(validate_task(*args))
        assert not rep.passed


def test_empty_and_inconsistent_metadata(sample):
    t, spec, meta, png = _item(sample)
    empty = RenderMeta(spec_id=meta.spec_id, spec_pixel_hash=meta.spec_pixel_hash, image_sha256=meta.image_sha256,
                       width=meta.width, height=meta.height)
    rep = _ok(validate_task(t, spec, empty, png, t.fault))
    assert not rep.passed
    shuffled = meta.model_copy(update={"texts": list(reversed(meta.texts))[:5]})
    assert not _ok(validate_task(t, spec, shuffled, png, t.fault)).passed
    nan = meta.model_copy(update={"width": 0, "height": 0})
    assert not _ok(validate_task(t, spec, nan, png, t.fault)).passed


def test_hostile_task_text(sample):
    for pt in ("bar_read_value", "table_lookup", "line_peak", None):
        t, spec, meta, png = _item(sample, pt)
        for q in ("", "\x00" * 50, '"' * 301, "x" * 100_000, "‮\"a\"퟿ \"b\""):
            rep = _ok(validate_task(t.model_copy(update={"question": q}), spec, meta, png, t.fault))
            assert not rep.passed or t.family == "audit"
        meta_t = t.meta | {"widget_id": None, "peak_index": "x", "series": 7}
        _ok(validate_task(t.model_copy(update={"meta": meta_t}), spec, meta, png, t.fault))


def test_crash_is_reported_not_raised(sample, monkeypatch):
    """An exception inside a check becomes a failed ``validator_crash`` check and the other checks still run."""
    from dashguard.validate import checks

    t, spec, meta, png = _item(sample)

    def boom(ctx):
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr(checks, "CHECKS", [("layout_legibility", boom)] + [c for c in checks.CHECKS if c[0] != "layout_legibility"])
    rep = _ok(checks.validate_task(t, spec, meta, png, t.fault))
    crash = [c for c in rep.checks if c.name == "validator_crash"]
    assert len(crash) == 1 and not crash[0].passed and "synthetic failure" in crash[0].detail
    assert not rep.passed and len(rep.checks) >= 8


def test_deterministic(sample):
    """Same inputs -> byte-identical report, also after running other tasks in between (no hidden state)."""
    items = [it for it in sample.items[::31]][:10]
    first = [validate_task(t, s, m, p, t.fault).model_dump_json() for t, s, m, p in items]
    for t, s, m, p in reversed(items):  # a different order must not matter
        validate_task(t, s, m, p, t.fault)
    second = [validate_task(t, s, m, p, t.fault).model_dump_json() for t, s, m, p in items]
    assert first == second
    # and equal to the reports computed in the worker processes of the fixture
    ref = {r.task_id: r.model_dump_json() for r in sample.reports}
    assert all(ref[t.task_id] == f for (t, _s, _m, _p), f in zip(items, first))


def test_does_not_mutate_its_inputs(sample):
    t, spec, meta, png = sample.items[3]
    before = (t.model_dump_json(), spec.model_dump_json(), meta.model_dump_json(), Path(png).read_bytes())
    validate_task(t, spec, meta, png, t.fault)
    assert before == (t.model_dump_json(), spec.model_dump_json(), meta.model_dump_json(), Path(png).read_bytes())


def test_speed(sample):
    items = sample.items[::11][:30]
    for t, s, m, p in items[:3]:  # warm caches
        validate_task(t, s, m, p, t.fault)
    t0 = time.perf_counter()
    worst = 0.0
    for t, s, m, p in items:
        a = time.perf_counter()
        validate_task(t, s, m, p, t.fault)
        worst = max(worst, time.perf_counter() - a)
    mean = (time.perf_counter() - t0) / len(items)
    assert mean < 0.15 and worst < 0.5, (mean, worst)
