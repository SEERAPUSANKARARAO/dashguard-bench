"""GROUP D: trivial (image-free or metadata-only) predictors on the frozen dataset versus the class prior.
Reads DASHGUARD_DATASET (default runs/full/dataset). Strict xfail = a shortcut the red-team found to beat the prior."""
from __future__ import annotations

import collections
import hashlib
import json
import os
import re
from pathlib import Path

import pytest

DS = Path(os.environ.get("DASHGUARD_DATASET", "runs/full/dataset"))
pytestmark = pytest.mark.skipif(not (DS / "tasks.jsonl").is_file(), reason="dataset missing")


def load():
    tasks = [json.loads(l) for l in (DS / "tasks.jsonl").read_text().splitlines() if l.strip()]
    qs = {json.loads(l)["task_id"]: json.loads(l) for l in (DS / "blind" / "questions.jsonl").read_text().splitlines() if l.strip()}
    order = {tid: i for i, tid in enumerate(qs)}
    return tasks, qs, order


def faulty(t):
    return not t["answer"]["value"]["consistent"]


def audits():
    tasks, qs, order = load()
    return [t for t in tasks if t["family"] == "audit"], qs, order


def best_loo(rows, featfn, labelfn):
    """leave-one-out majority-vote accuracy of a categorical feature."""
    groups = collections.defaultdict(list)
    for i, r in enumerate(rows):
        groups[featfn(r)].append(i)
    prior_lbl = collections.Counter(labelfn(r) for r in rows).most_common(1)[0][0]
    ok = 0
    for i, r in enumerate(rows):
        rest = [labelfn(rows[j]) for j in groups[featfn(r)] if j != i]
        pred = collections.Counter(rest).most_common(1)[0][0] if rest else prior_lbl
        ok += pred == labelfn(r)
    return ok / len(rows)


def prior(rows, labelfn):
    return collections.Counter(labelfn(r) for r in rows).most_common(1)[0][1] / len(rows)


def test_blind_ids_names_order_and_png_size_do_not_predict_clean_vs_faulty():
    aud, qs, order = audits()
    size = lambda t: os.path.getsize(DS / "blind" / qs[t["task_id"]]["image"]) // 4096  # 4 KiB buckets
    feats = {
        "task_id_first_hex": lambda t: t["task_id"][1],
        "image_name_first_hex": lambda t: qs[t["task_id"]]["image"].split("/")[1][0],
        "blind_order_decile": lambda t: order[t["task_id"]] * 10 // len(qs),
        "png_size_4k_bucket": size,
        "image_dimensions": lambda t: "x",
    }
    p = prior(aud, faulty)
    for name, f in feats.items():
        acc = best_loo(aud, f, faulty)
        assert acc <= p + 0.08, f"{name}: LOO accuracy {acc:.3f} vs prior {p:.3f}"


def test_audit_question_text_is_identical_for_all_audit_tasks():
    aud, qs, _ = audits()
    assert len({qs[t["task_id"]]["question"] for t in aud}) == 1


@pytest.mark.xfail(strict=True, reason="RED-TEAM D1 SUCCEEDED: theme is a (weak) shortcut. Base dashboards only use light/contrast "
                   "(plan_groups note: 'only uses 2 of the 4 themes'); dark and warm occur ONLY on restyled FAULTY twins (13/80), never on a clean dashboard")
def test_every_theme_occurs_on_both_clean_and_faulty_dashboards():
    aud, _, _ = audits()
    by = collections.defaultdict(set)
    for t in aud:
        by[t["meta"]["theme"]].add(faulty(t))
    assert all(len(v) == 2 for v in by.values()), {k: sorted(v) for k, v in by.items()}


@pytest.mark.xfail(strict=True, reason="RED-TEAM D2 SUCCEEDED: pack-structure shortcut. The 12 clean controls have no twin; every faulty dashboard has a "
                   "near-duplicate (its clean twin) in the pack. Rule 'printed header shared with another image => faulty' scores 60.5% vs 52.6% prior; "
                   "pixel-diffing a (faulty, clean) pair localises the faulty panel 42/42. Only exploitable if a model sees several tasks at once.")
def test_pack_structure_does_not_beat_prior():
    aud, qs, _ = audits()
    key = {}
    for t in aud:
        m = json.loads((DS / "render_meta" / f"{t['spec_id']}.json").read_text())
        key[t["task_id"]] = tuple(x["text"] for x in m["texts"] if x["widget_id"] is None)  # OCR-able dashboard header
    cnt = collections.Counter(key.values())
    acc = sum((cnt[key[t["task_id"]]] > 1) == faulty(t) for t in aud) / len(aud)
    assert acc <= prior(aud, faulty) + 0.05, f"{acc:.3f}"


@pytest.mark.xfail(strict=True, reason="RED-TEAM D3 SUCCEEDED (minor): probe answer priors: BOOL probes are 9/13 false (69%), COUNT answer 1 is 15/28 (54%)")
def test_probe_answer_priors_are_near_uniform():
    tasks, _, _ = load()
    b = [t["answer"]["value"] for t in tasks if t["family"] == "probe" and t["answer"]["kind"] == "bool"]
    c = [t["answer"]["value"] for t in tasks if t["family"] == "probe" and t["answer"]["kind"] == "count"]
    assert max(collections.Counter(b).values()) / len(b) <= 0.6
    assert max(collections.Counter(c).values()) / len(c) <= 0.4


def test_choice_answer_position_is_not_a_shortcut():
    tasks, qs, _ = load()
    ch = [t for t in tasks if t["family"] == "probe" and t["answer"]["kind"] == "choice"]
    pos = collections.Counter(qs[t["task_id"]]["options"].index(t["answer"]["value"]) for t in ch)
    assert max(pos.values()) / len(ch) <= 0.35  # observed 0.26 (index 2)


def test_blind_png_has_no_ancillary_metadata_chunks():
    import struct
    for p in sorted((DS / "blind" / "images").glob("*.png"))[:40]:
        d = p.read_bytes(); pos = 8; kinds = set()
        while pos < len(d):
            ln = struct.unpack(">I", d[pos:pos + 4])[0]; kinds.add(d[pos + 4:pos + 8]); pos += 12 + ln
        assert kinds <= {b"IHDR", b"IDAT", b"IEND"}, kinds
