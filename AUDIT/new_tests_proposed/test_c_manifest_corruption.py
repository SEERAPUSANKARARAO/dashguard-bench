"""GROUP C: answer / manifest / blind-pack corruption. A dataset directory is copied to tmp, corrupted, and the
repo's own dataset-level checks (validate_dataset, audit_blind_pack, run_eval loader, scorer) must notice.
Attacks the red-team found to be UNDETECTED are strict xfail (RED-TEAM Cn SUCCEEDED)."""
from __future__ import annotations

import json
import os
import shutil
import struct
import zlib
from pathlib import Path

import pytest

SMALL = Path(os.environ.get("DASHGUARD_SMALL_DATASET", "runs/demo/dataset"))


@pytest.fixture()
def ds(tmp_path):
    if not (SMALL / "tasks.jsonl").is_file():
        pytest.skip("small dataset missing")
    d = tmp_path / "dataset"
    shutil.copytree(SMALL, d)
    return d


def _rows(p):
    return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]


def _write(p, rows):
    Path(p).write_text("".join(json.dumps(r) + "\n" for r in rows))


def _detected(ds) -> bool:
    from dashguard.validate import audit_blind_pack, validate_dataset
    try:
        bad = [r for r in validate_dataset(ds) if not r.passed]
    except Exception:
        return True  # an exception is a (crude) detection, not silent acceptance
    leaks = audit_blind_pack(ds)["n_leaks"]
    return bool(bad) or leaks > 0


def test_pristine_copy_is_clean(ds):
    assert not _detected(ds)


def test_wrong_reference_answer_detected(ds):
    rows = _rows(ds / "tasks.jsonl")
    a = next(r for r in rows if r["family"] == "audit" and r["fault"])
    a["answer"]["value"]["consistent"] = True
    a["answer"]["value"]["fault_type"] = "none"
    _write(ds / "tasks.jsonl", rows)
    assert _detected(ds)


def test_wrong_panel_in_answer_detected(ds):
    rows = _rows(ds / "tasks.jsonl")
    a = next(r for r in rows if r["family"] == "audit" and r["fault"])
    spec = json.loads((ds / "specs" / f"{a['spec_id']}.json").read_text())
    titles = [w["title"] for w in spec["widgets"] if w["title"] != a["answer"]["value"]["faulty_widget"]]
    a["answer"]["value"]["faulty_widget"] = titles[0]
    _write(ds / "tasks.jsonl", rows)
    assert _detected(ds)


def test_wrong_fault_category_detected(ds):
    rows = _rows(ds / "tasks.jsonl")
    a = next(r for r in rows if r["family"] == "audit" and r["fault"])
    a["answer"]["value"]["fault_type"] = "legend_swap" if a["answer"]["value"]["fault_type"] != "legend_swap" else "blank_panel"
    _write(ds / "tasks.jsonl", rows)
    assert _detected(ds)


def test_task_missing_from_tasks_jsonl_but_in_blind_pack_detected(ds):
    rows = _rows(ds / "tasks.jsonl")
    _write(ds / "tasks.jsonl", rows[1:])
    assert _detected(ds)


@pytest.mark.xfail(strict=True, reason="RED-TEAM C5 SUCCEEDED: a task deleted from the BLIND pack (questions.jsonl) while still in "
                   "tasks.jsonl is not detected by audit_blind_pack/validate_dataset (it surfaces only as lower coverage in metrics)")
def test_task_missing_from_blind_pack_detected(ds):
    rows = _rows(ds / "blind" / "questions.jsonl")
    _write(ds / "blind" / "questions.jsonl", rows[1:])
    assert _detected(ds)


@pytest.mark.xfail(strict=True, reason="RED-TEAM C6 SUCCEEDED: an exact duplicate task line in tasks.jsonl passes every dataset check")
def test_duplicate_task_id_detected(ds):
    rows = _rows(ds / "tasks.jsonl")
    _write(ds / "tasks.jsonl", rows + [rows[0]])
    assert _detected(ds)


def test_wrong_image_hash_in_meta_detected(ds):
    rows = _rows(ds / "tasks.jsonl")
    sid = rows[0]["spec_id"]
    p = ds / "render_meta" / f"{sid}.json"
    m = json.loads(p.read_text())
    m["image_sha256"] = "0" * 64
    p.write_text(json.dumps(m))
    assert _detected(ds)


def test_image_question_mismatch_detected(ds):
    rows = _rows(ds / "tasks.jsonl")
    a, b = [r for r in rows if r["spec_id"] != rows[0]["spec_id"]][:1] + [rows[0]]
    a["image_path"], b["image_path"] = b["image_path"], a["image_path"]
    _write(ds / "tasks.jsonl", rows)
    assert _detected(ds)


def test_extra_hidden_field_in_blind_pack_detected(ds):
    rows = _rows(ds / "blind" / "questions.jsonl")
    rows[0]["fault_type"] = "legend_swap"
    _write(ds / "blind" / "questions.jsonl", rows)
    from dashguard.eval.runner import load_items
    from dashguard.validate import audit_blind_pack
    assert audit_blind_pack(ds)["n_leaks"] > 0
    with pytest.raises(Exception):  # the evaluator must also refuse to send it
        load_items(ds / "blind", "image")


@pytest.mark.xfail(strict=True, reason="RED-TEAM C11 SUCCEEDED: two blind-pack images swapped between tasks (models would be asked the "
                   "wrong question about each image) is not detected: the pack is never compared with dataset/images or render_meta sha256")
def test_blind_images_swapped_between_two_tasks_detected(ds):
    """The pack handed to models must contain the image that belongs to each question (hash-bound to the dataset)."""
    rows = _rows(ds / "blind" / "questions.jsonl")
    a, b = ds / "blind" / rows[0]["image"], ds / "blind" / rows[1]["image"]
    ta, tb = a.read_bytes(), b.read_bytes()
    if ta == tb:
        pytest.skip("identical images")
    a.write_bytes(tb)
    b.write_bytes(ta)
    from dashguard.validate import audit_blind_pack
    assert audit_blind_pack(ds)["n_leaks"] > 0


def _png_with_text_chunk(data: bytes, key: str, val: str) -> bytes:
    pos = 8
    out = data[:8]
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos:pos + 12 + ln]
        if typ == b"IDAT":
            body = b"tEXt" + key.encode() + b"\x00" + val.encode()
            out += struct.pack(">I", len(body) - 4) + body + struct.pack(">I", zlib.crc32(body))
        out += chunk
        pos += 12 + ln
        if typ == b"IDAT":
            out += data[pos:]
            break
    return out


@pytest.mark.xfail(strict=True, reason="RED-TEAM C10 SUCCEEDED: a blind-pack image carrying the answer in a PNG tEXt chunk (or any "
                   "re-encoded image) is not detected: audit_blind_pack only checks that the file exists")
def test_blind_image_with_metadata_chunk_detected(ds):
    rows = _rows(ds / "blind" / "questions.jsonl")
    p = ds / "blind" / rows[0]["image"]
    p.write_bytes(_png_with_text_chunk(p.read_bytes(), "answer", "legend_swap"))
    from dashguard.validate import audit_blind_pack
    assert audit_blind_pack(ds)["n_leaks"] > 0


@pytest.mark.xfail(strict=True, reason="RED-TEAM C12 SUCCEEDED: metrics.json / run_meta.json carry no hash of the dataset or blind pack, "
                   "so a result file cannot be tied to the frozen task set")
def test_results_are_bound_to_dataset_hash(ds, tmp_path):
    from dashguard.eval import get_provider, run_eval, score_responses
    out = tmp_path / "res"
    resp = run_eval(ds / "blind", get_provider("baseline:always_consistent"), "always_consistent", out, show_progress=False, concurrency=1)
    score_responses(ds / "tasks.jsonl", resp, out)
    blob = (out / "run_meta.json").read_text() + (out / "metrics.json").read_text()
    man = json.loads((ds / "manifest.json").read_text())
    assert man["tasks_sha256"] in blob
