"""Builders for report tests: a real (tiny) dataset plus FAKE model runs written through the ``file``
provider, hand-made validation/mutation/repro/review artefacts. Fake runs exist ONLY in tests."""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path
from typing import Callable, Optional

from dashguard.cli import main as cli_main
from dashguard.io import dump_json, read_jsonl
from dashguard.models import AnswerKind, AuditTruth, BuildConfig, CheckResult, Task, ValidationReport


def build_base(out: Path, baselines: bool = True) -> Path:
    """Smoke dataset without validation (fast, ~3 s) and optionally the no-API baselines."""
    from dashguard.pipeline import build_dataset

    build_dataset(BuildConfig(n_per_fault=2, n_clean=2, probes_per_group=2), out, workers=1, validate=False,
                  log=lambda s: None)
    if baselines:
        cli_main(["baselines", "--out", str(out)])
    return out


def clone(src: Path, dst: Path) -> Path:
    shutil.copytree(src, dst)
    return dst


def _wrong_probe(t: Task):
    a = t.answer
    if a.kind in (AnswerKind.NUMBER, AnswerKind.COUNT):
        return float(a.value) + 10 * (abs(float(a.value)) + 1)
    if a.kind == AnswerKind.BOOL:
        return not bool(a.value)
    opts = [o for o in (a.options or []) if o != a.value]
    return opts[0] if opts else "unknown"


def answer_for(t: Task, correct: bool) -> str:
    """raw_text a model could have written for task ``t`` (right or wrong)."""
    if t.family == "audit":
        truth = AuditTruth.model_validate(t.answer.value)
        if correct:
            payload = {"consistent": truth.consistent, "fault_type": truth.fault_type.value,
                       "faulty_widget": truth.faulty_widget, "faulty_element": truth.faulty_element, "explanation": "test"}
        else:  # a wrong answer: says consistent on faulty, faulty on clean
            payload = ({"consistent": True, "fault_type": "none", "faulty_widget": None, "faulty_element": None,
                        "explanation": "test"} if not truth.consistent else
                       {"consistent": False, "fault_type": "blank_panel", "faulty_widget": "Nowhere",
                        "faulty_element": None, "explanation": "test"})
    else:
        payload = {"answer": t.answer.value if correct else _wrong_probe(t)}
    return json.dumps(payload)


def fake_run(run: Path, model: str, condition: str = "image",
             correct_fn: Optional[Callable[[int, Task], bool]] = None) -> Path:
    """FAKE model run: writes answers, imports them via the file provider and scores them."""
    correct_fn = correct_fn or (lambda i, t: i % 3 != 0)
    tasks = sorted(read_jsonl(run / "dataset" / "tasks.jsonl", Task), key=lambda t: t.task_id)
    ans = run / f"_answers_{model}_{condition}.jsonl"
    with ans.open("w") as f:
        for i, t in enumerate(tasks):
            f.write(json.dumps({"task_id": t.task_id, "raw_text": answer_for(t, correct_fn(i, t))}) + "\n")
    if condition == "text_layer":
        from dashguard.eval import export_text_layer_pack

        export_text_layer_pack(run / "dataset", run / "text_layer_pack")
    cli_main(["import-answers", "--out", str(run), "--answers", str(ans), "--model", model, "--condition", condition])
    return ans


def add_validation(run: Path, fail_every: int = 7) -> None:
    """Hand-made ValidationReports keyed by the PRE-opaque id, plus rejected.json (as the pipeline writes it)."""
    ds = run / "dataset"
    tasks = list(read_jsonl(ds / "tasks.jsonl", Task))
    (ds / "validation").mkdir(exist_ok=True)
    for i, t in enumerate(tasks):
        oid = t.meta["orig_task_id"]
        checks = [CheckResult(name="schema_ok", passed=True), CheckResult(name="image_hash", passed=True),
                  CheckResult(name="pixel_rederivation", passed=i % fail_every != 0, severity="warn", detail="bar off by 2px")]
        dump_json(ds / "validation" / f"{oid}.json", ValidationReport(task_id=oid, passed=True, checks=checks))
    bad = "g99999-base-audit"
    dump_json(ds / "validation" / f"{bad}.json", ValidationReport(task_id=bad, passed=False, checks=[
        CheckResult(name="schema_ok", passed=True),
        CheckResult(name="text_rederivation", passed=False, detail="printed 1,200 vs answer 1,250")]))
    dump_json(ds / "rejected.json", {"rejected": [{"task_id": bad, "failed": ["text_rederivation"]}], "build_errors": []})


def add_mutation(run: Path) -> None:
    dump_json(run / "validation_mutation.json", {
        "n_mutants": 40, "n_caught": 38, "catch_rate": 0.95,
        "by_mutation": {"wrong_answer_value": {"n": 10, "caught": 10}, "wrong_widget_title": {"n": 10, "caught": 10},
                        "image_swapped": {"n": 10, "caught": 10}, "bar_tweaked_after_render": {"n": 10, "caught": 8}},
        "survivors": [{"name": "bar_tweaked_after_render", "task_id": "g1-base-audit", "detail": "tweak below threshold"}]})


def add_repro(run: Path, identical: bool = True) -> None:
    dump_json(run / "repro.json", {"seed": 20261204, "tasks_sha256_a": "a" * 64, "tasks_sha256_b": ("a" if identical else "b") * 64,
                                   "identical": identical, "n_images": 34, "image_hash_mismatches": 0 if identical else 2})


def add_review(run: Path, n: int = 5, reviewed: int = 3) -> None:
    p = run / "human_review"
    p.mkdir(exist_ok=True)
    with (p / "review.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["task_id", "question", "reference_answer", "reviewer_verdict", "notes"])
        for i in range(n):
            w.writerow([f"t{i}", "q", "a", "agree" if i < reviewed else "", ""])
