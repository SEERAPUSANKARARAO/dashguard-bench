#!/usr/bin/env python3
"""Check that the prompt_sha256 recorded in every responses.jsonl row equals the SHA-256 of the
prompt rebuilt from the blind pack (image / question_only) or the text-layer pack (text_layer).

Read-only.  Imports ONLY dashguard.eval.prompts and dashguard.models (prompt construction, not
scoring or metrics).  Run from the repo root:  python3 AUDIT/tools/check_prompt_hashes.py
Writes AUDIT/tools/prompt_hash_check.json.
"""
import json
import sys

sys.dont_write_bytecode = True  # never write .pyc files into the repo
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dashguard.eval.prompts import build_prompt, prompt_sha256, template_fingerprint  # noqa: E402
from dashguard.models import BlindItem  # noqa: E402

out = {"template_fingerprint_now": template_fingerprint(), "runs": {}}
for tier in ("full", "hard"):
    blind = {}
    for l in open(ROOT / "runs" / tier / "dataset" / "blind" / "questions.jsonl", encoding="utf-8"):
        if l.strip():
            d = json.loads(l)
            blind[d["task_id"]] = BlindItem.model_validate({k: d[k] for k in ("task_id", "image", "question", "answer_kind", "options")})
    tl = {}
    for l in open(ROOT / "runs" / tier / "text_layer_pack" / "questions.jsonl", encoding="utf-8"):
        if l.strip():
            d = json.loads(l)
            it = BlindItem.model_validate({k: d[k] for k in ("task_id", "image", "question", "answer_kind", "options")})
            object.__setattr__(it, "text_layer", d["text_layer"])
            tl[d["task_id"]] = it
    for rd in sorted((ROOT / "runs" / tier / "results").iterdir()):
        meta = json.load(open(rd / "run_meta.json"))
        cond = meta["condition"]
        rows = [json.loads(l) for l in open(rd / "responses.jsonl", encoding="utf-8") if l.strip()]
        ok = bad = 0
        for r in rows:
            item = (tl if cond == "text_layer" else blind)[r["task_id"]]
            try:
                h = prompt_sha256(build_prompt(item, cond))
            except Exception as e:  # noqa: BLE001
                h = f"ERR {e}"
            if h == r.get("prompt_sha256"):
                ok += 1
            else:
                bad += 1
        out["runs"][f"{tier}/{rd.name}"] = {"condition": cond, "rows": len(rows), "prompt_sha_matches": ok, "mismatches": bad,
                                          "template_sha_in_meta": meta.get("prompt_template_sha256"),
                                          "template_sha_matches_current_code": meta.get("prompt_template_sha256") == out["template_fingerprint_now"]}
(ROOT / "AUDIT" / "tools" / "prompt_hash_check.json").write_text(json.dumps(out, indent=1))
tot_bad = sum(v["mismatches"] for v in out["runs"].values())
print("runs:", len(out["runs"]), "total prompt-hash mismatches:", tot_bad)
for k, v in out["runs"].items():
    if v["mismatches"] or not v["template_sha_matches_current_code"]:
        print("  ", k, v)
