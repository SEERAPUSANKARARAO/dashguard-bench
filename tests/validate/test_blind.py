"""Blind-pack safety: the validator's blind_safety check on single tasks, and a mini pipeline build whose hidden ids
(assigned AFTER validation) are scanned by ``audit_blind_pack``."""
from __future__ import annotations

import json
import shutil

import pytest

from dashguard.models import BuildConfig
from dashguard.validate import audit_blind_pack, blind_leaks, load_items, validate_dataset, validate_task


def _blind_ok(rep):
    return next(c for c in rep.checks if c.name == "blind_safety").passed


def test_clean_samples_have_no_leaks(sample):
    assert all(not blind_leaks(it[0]) for it in sample.items)


def test_leaks_are_detected(sample):
    t, spec, meta, png = next(it for it in sample.items if it[0].probe_type == "bar_argmax")
    word = "value_mismatch"
    for bad in (t.model_copy(update={"question": t.question + f" ({word})"}),
                t.model_copy(update={"question": t.question + f" see {spec.spec_id}-restyle-1"}),
                t.model_copy(update={"question": t.question + " clean_twin"}),
                t.model_copy(update={"question": t.question + f" answer: {t.answer.value}"})):
        assert blind_leaks(bad), bad.question[-40:]
        assert not _blind_ok(validate_task(bad, spec, meta, png, bad.fault))


def test_task_leak_through_options_is_detected(sample):
    t, spec, meta, png = next(it for it in sample.items if it[0].answer.options)
    bad = t.model_copy(update={"answer": t.answer.model_copy(update={"options": list(t.answer.options) + ["blank_panel"]})})
    assert blind_leaks(bad)


@pytest.fixture(scope="module")
def mini_dataset(tmp_path_factory):
    from dashguard.pipeline import build_dataset

    cfg = BuildConfig(seed=4711, n_per_fault=1, n_clean=2, probes_per_group=2, complexities=[2],
                      domains=["retail", "manufacturing"], restyle_fraction=1.0)
    out = tmp_path_factory.mktemp("mini")
    ds = build_dataset(cfg, out, workers=1, validate=True, log=lambda *_: None)
    return ds


def test_hidden_ids_are_opaque_and_revalidate(mini_dataset):
    ds = mini_dataset
    items = load_items(ds)
    assert len(items) >= 15
    assert all(t.task_id.startswith("t") and t.meta.get("orig_task_id") for t, *_ in items)
    reps = validate_dataset(ds)
    bad = [(r.task_id, [c.name for c in r.checks if not c.passed and c.severity == "error"]) for r in reps if not r.passed]
    assert not bad, bad  # re-validation after the id rewrite (what a reviewer would do) is clean
    assert audit_blind_pack(ds) == {"n_items": len(items), "n_leaks": 0, "leaks": []}


def test_blind_pack_scan_catches_planted_leaks(mini_dataset, tmp_path):
    ds = tmp_path / "ds"
    shutil.copytree(mini_dataset, ds)
    qfile = ds / "blind" / "questions.jsonl"
    rows = [json.loads(l) for l in qfile.read_text().splitlines()]
    assert audit_blind_pack(ds)["n_leaks"] == 0
    rows[0]["question"] += " [fault: legend_swap]"
    rows[1]["extra_field"] = "x"
    tasks = {json.loads(l)["task_id"]: json.loads(l) for l in (ds / "tasks.jsonl").read_text().splitlines()}
    rows[2]["question"] += " " + tasks[rows[2]["task_id"]]["meta"]["orig_task_id"]
    spec_id = next((ds / "specs").glob("*.json")).stem
    img = ds / "blind" / rows[3]["image"]
    named = img.with_name(f"{spec_id}.png")
    shutil.copyfile(img, named)
    rows[3]["image"] = f"images/{named.name}"
    qfile.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    res = audit_blind_pack(ds)
    joined = " | ".join(res["leaks"])
    assert res["n_leaks"] >= 4, res
    assert "legend_swap" in joined and "unexpected fields" in joined and "spec id" in joined
