"""load_run: separation of mock runs, validation id mapping, tolerant loading, findings."""
from __future__ import annotations

import json
import shutil

from dashguard.io import read_jsonl
from dashguard.models import Task
from dashguard.report.data import (
    dataset_counts, load_run, pct, review_summary, validation_check_stats, wilson,
)
from dashguard.report.findings import ci_text, compare_phrase, generate_findings, norm


def test_load_missing_and_empty(tmp_path):
    for d in (tmp_path / "nope", tmp_path):
        rd = load_run(d)
        assert rd.tasks == [] and rd.runs == [] and rd.mock_runs == [] and not rd.has_dataset()
        assert rd.validation == {} and rd.mutation is None and rd.repro is None and rd.review is None


def test_mock_runs_are_separated_at_load(full_run):
    rd = load_run(full_run)
    assert [r.model_id for r in rd.mock_runs] == ["mock-zzz-vlm"]
    assert all(r.is_mock for r in rd.mock_runs)
    assert not any(r.is_mock or "mock" in r.provider.lower() or "mock" in r.model_id.lower() for r in rd.runs)
    assert {r.model_id for r in rd.real_models()} == {"fake-alpha", "fake-beta"}
    assert {r.model_id for r in rd.baselines()} == {"always_consistent", "always_faulty_majority_class", "uniform_random"}
    assert all(r.kind == "mock" for r in rd.mock_runs)


def test_a_mock_block_listed_under_runs_is_still_treated_as_mock(base_run):
    """Defence in depth: a metrics.json that wrongly lists a mock run under 'runs' must not reach the main report."""
    from dashguard.cli import main as cli

    cli(["eval", "--out", str(base_run), "--provider", "mock", "--model", "mock-zzz-vlm"])
    p = base_run / "results" / "mock__mock-zzz-vlm__image" / "metrics.json"
    m = json.loads(p.read_text())
    m["runs"], m["mock_runs"] = m["mock_runs"], []
    p.write_text(json.dumps(m))
    rd = load_run(base_run)
    assert [r.model_id for r in rd.mock_runs] == ["mock-zzz-vlm"]
    assert all(r.model_id != "mock-zzz-vlm" for r in rd.runs)
    from dashguard.report import build_report

    html = build_report(base_run).read_text()
    k = html.find('id="appendix-mock"')
    assert k > 0 and "mock-zzz-vlm" not in html[:k]


def test_runs_sorted_models_first_best_first(full_run):
    rd = load_run(full_run)
    names = [(r.is_baseline, r.name, r.condition) for r in rd.runs]
    assert names[0][1] == "fake-alpha" or names[0][1] == "fake-beta"
    firsts = [r.is_baseline for r in rd.runs]
    assert firsts == sorted(firsts)  # models before baselines
    models = [r.acc for r in rd.runs if not r.is_baseline]
    assert models == sorted(models, reverse=True)


def test_validation_is_keyed_by_original_task_id(full_run):
    rd = load_run(full_run)
    assert rd.validation and all(t.meta["orig_task_id"] in rd.validation for t in rd.tasks)
    t = rd.tasks[0]
    assert t.task_id != rd.orig_id(t)
    rep = rd.validation_for(t)
    assert rep is not None and rep.task_id == rd.orig_id(t)
    assert "g99999-base-audit" in rd.validation and "g99999-base-audit" not in {rd.orig_id(x) for x in rd.tasks}


def test_validation_for_without_reports_is_none(base_run):
    rd = load_run(base_run)
    assert rd.validation_for(rd.tasks[0]) is None


def test_metrics_recomputed_when_metrics_json_missing(full_run):
    d = full_run / "results" / "file__fake-alpha__image"
    expected = json.loads((d / "metrics.json").read_text())["runs"][0]["overall"]
    (d / "metrics.json").unlink()
    rd = load_run(full_run)
    run = next(r for r in rd.real_models() if r.model_id == "fake-alpha" and r.condition == "image")
    assert run.overall["correct"] == expected["correct"] and run.overall["n"] == expected["n"]
    assert any("recomputed" in n for n in rd.notes)


def test_unscored_run_is_noted_not_listed(full_run):
    d = full_run / "results" / "file__fake-beta__image"
    (d / "metrics.json").unlink()
    (d / "scores.jsonl").unlink()
    rd = load_run(full_run)
    assert all(r.model_id != "fake-beta" for r in rd.runs)
    assert any("not scored" in n for n in rd.notes)


def test_scores_and_responses_lookup(full_run):
    rd = load_run(full_run)
    run = next(r for r in rd.real_models() if r.model_id == "fake-alpha" and r.condition == "image")
    sc, rs = rd.run_scores(run), rd.run_responses(run)
    assert len(sc) == len(rs) == len(rd.tasks)
    assert set(sc) == {t.task_id for t in rd.tasks}


def test_corrupt_files_become_notes_not_exceptions(full_run):
    (full_run / "dataset" / "validation" / "zzz.json").write_text("not json")
    (full_run / "results" / "file__fake-alpha__image" / "scores.jsonl").write_text("garbage\n{}\n")
    rd = load_run(full_run)
    assert any("zzz.json" in n for n in rd.notes)
    assert rd.tasks


def test_review_summary():
    assert review_summary(None) is None
    s = review_summary([{"task_id": "a", "reviewer_verdict": "Agree"}, {"task_id": "b", "reviewer_verdict": ""},
                        {"task_id": "c", "reviewer_verdict": "disagree"}])
    assert s["n_rows"] == 3 and s["n_reviewed"] == 2 and s["verdicts"] == {"agree": 1, "disagree": 1}
    assert s["verdict_column"] == "reviewer_verdict"
    assert review_summary([{"a": "1"}])["n_reviewed"] == 0 and review_summary([])["n_rows"] == 0


def test_review_csv_loaded(full_run):
    rs = review_summary(load_run(full_run).review)
    assert rs["n_rows"] == 5 and rs["n_reviewed"] == 3


def test_validation_check_stats(full_run):
    rd = load_run(full_run)
    stats = {s["name"]: s for s in validation_check_stats(rd.validation.values())}
    assert stats["schema_ok"]["rate"] == 1.0 and stats["schema_ok"]["n"] == len(rd.validation)
    px = stats["pixel_rederivation"]
    assert px["warn"] > 0 and px["error"] == 0 and px["passed"] + px["warn"] == px["n"]
    assert 0 <= px["ci_low"] <= px["rate"] <= px["ci_high"] <= 1
    assert stats["text_rederivation"]["error"] == 1


def test_dataset_counts_match_tasks(base_run):
    rd = load_run(base_run)
    c = dataset_counts(rd.tasks)
    assert sum(c["family"].values()) == len(rd.tasks)
    assert c["n_images"]["images"] == len({t.spec_id for t in rd.tasks})
    assert sum(c["variant"].values()) == len(rd.tasks)
    manifest = json.loads((base_run / "dataset" / "manifest.json").read_text())
    assert manifest["n_tasks"] == len(rd.tasks)


def test_wilson_and_pct():
    lo, hi = wilson(38, 51)
    assert 0.60 < lo < 0.62 and 0.84 < hi < 0.85
    lo, hi = wilson(0, 10)
    assert lo == 0.0 and 0.2 < hi < 0.35  # an observed 0 still has a wide upper bound
    assert pct(None) == "n/a" and pct(0.5) == "50%" and pct(0.123, 1) == "12.3%"


# ---------------------------------------------------------------- findings
def test_findings_carry_n_and_ci(full_run):
    fs = generate_findings(load_run(full_run))
    assert fs
    text = " ".join(f.text for f in fs)
    assert "95% CI" in text and "mock" not in text.lower()
    e = norm({"accuracy": 0.75, "correct": 38, "n": 51, "ci_low": 0.61, "ci_high": 0.84})
    assert ci_text(e) == "75% (38/51, 95% CI 61\u201384%)"
    e2 = norm({"rate": 0.5, "k": 2, "n": 4, "ci_low": 0.15, "ci_high": 0.85})
    assert ci_text(e2) == "50% (2/4, 95% CI 15\u201385%)"
    assert norm({"accuracy": None, "n": 0}) is None and norm(None) is None


def test_findings_on_empty_run(tmp_path):
    assert all("%" not in f.text for f in generate_findings(load_run(tmp_path)))


def test_compare_phrase_uses_interval_overlap():
    a = norm({"accuracy": 0.9, "n": 50, "ci_low": 0.78, "ci_high": 0.96})
    b = norm({"accuracy": 0.3, "n": 50, "ci_low": 0.19, "ci_high": 0.44})
    c = norm({"accuracy": 0.8, "n": 50, "ci_low": 0.67, "ci_high": 0.89})
    assert compare_phrase(a, b, "A", "B") == "the 95% intervals do not overlap, with A higher than B"
    assert compare_phrase(b, a, "B", "A").endswith("B lower than A")
    assert "overlap, so no difference is established" in compare_phrase(a, c, "A", "C")


def test_tasks_jsonl_unchanged_by_loading(full_run):
    before = (full_run / "dataset" / "tasks.jsonl").read_bytes()
    load_run(full_run)
    assert (full_run / "dataset" / "tasks.jsonl").read_bytes() == before
    assert len(list(read_jsonl(full_run / "dataset" / "tasks.jsonl", Task))) == len(load_run(full_run).tasks)
