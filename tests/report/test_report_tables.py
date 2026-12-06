"""DataFrame helpers used by the Streamlit app (same numbers as the report)."""
from __future__ import annotations

import json

import pytest

from dashguard.report import tables as T
from dashguard.report.data import load_run


@pytest.fixture(scope="module")
def rd(full_run_master):
    return load_run(full_run_master)


def test_mock_excluded_unless_requested(rd):
    assert all(not r.is_mock for r in T.runs_for(rd))
    with_mock = T.runs_for(rd, include_mock=True)
    assert len(with_mock) == len(rd.runs) + 1 and sum(r.is_mock for r in with_mock) == 1


def test_leaderboard_df_matches_metrics(rd, full_run_master):
    df = T.leaderboard_df([r for r in T.runs_for(rd) if r.condition == "image"])
    assert not df["run"].str.contains("MOCK").any() and not df["run"].str.contains("mock").any()
    row = df[df["run"] == "fake-alpha"].iloc[0]
    m = json.loads((full_run_master / "results" / "file__fake-alpha__image" / "metrics.json").read_text())["runs"][0]
    assert row["overall"] == pytest.approx(m["overall"]["accuracy"]) and row["tasks"] == m["n_scored"]
    assert set(df["kind"]) == {"model", "baseline"}


def test_leaderboard_df_flags_mock_when_included(rd):
    df = T.leaderboard_df(T.runs_for(rd, include_mock=True))
    mocks = df[df["kind"] == "mock"]
    assert len(mocks) == 1 and mocks.iloc[0]["run"].endswith("[MOCK]")


def test_matrices_have_no_mock_columns_by_default(rd):
    runs = [r for r in T.runs_for(rd) if r.condition == "image"]
    for df in (T.by_fault_matrix(runs), T.by_probe_matrix(runs), T.by_capability_matrix(runs)):
        assert not any("mock" in c.lower() for c in df.columns)
        assert ((df.fillna(0) >= 0) & (df.fillna(0) <= 1)).all().all()
    assert T.by_fault_matrix(runs).index[-1] == "Clean (no fault)"  # clean control is the last row


def test_condition_matrix_has_one_column_per_model_condition(rd):
    cm = T.condition_matrix(T.runs_for(rd))
    assert {"fake-alpha | image", "fake-alpha | text_layer", "fake-alpha | question_only", "fake-beta | image"} == set(cm.columns)
    assert not any("baseline" in c for c in cm.columns)  # baselines have no conditions to compare


def test_filter_tasks(rd):
    tasks = rd.tasks
    assert T.filter_tasks(tasks) == tasks
    aud = T.filter_tasks(tasks, families=["audit"])
    assert aud and all(t.family == "audit" for t in aud)
    legend = T.filter_tasks(tasks, fault_types=["legend_swap"])
    assert legend and all(t.family == "audit" and t.fault.fault_type.value == "legend_swap" for t in legend)
    clean = T.filter_tasks(tasks, fault_types=["none"], families=["audit"])
    assert clean and all(t.fault is None for t in clean)
    pr = T.filter_tasks(tasks, probe_types=["read_kpi"])
    assert all(t.probe_type == "read_kpi" for t in pr)
    assert T.filter_tasks(tasks, families=["probe"], fault_types=["legend_swap"]) == []
    d = sorted({t.difficulty for t in tasks})[0]
    assert all(t.difficulty == d for t in T.filter_tasks(tasks, difficulties=[d]))
    assert all(t.variant == "base" for t in T.filter_tasks(tasks, variants=["base"]))


def test_task_table_and_reveal(rd):
    df = T.task_table(rd)
    assert len(df) == len(rd.tasks) and {"task_id", "family", "fault_type", "difficulty"} <= set(df.columns)
    t = next(t for t in rd.audits if t.fault is not None)
    r = T.reveal(rd, t)
    assert t.fault.widget_title in r["answer"] and r["evidence"]


def test_validation_rows_use_original_id(rd):
    t = rd.tasks[0]
    rows = T.validation_rows(rd, t)
    assert {r["check"] for r in rows} >= {"schema_ok", "image_hash", "pixel_rederivation"}
    assert all({"check", "passed", "severity", "detail"} <= set(r) for r in rows)


def test_model_results_for(rd):
    t = rd.tasks[0]
    runs = [r for r in T.runs_for(rd, include_mock=True) if r.condition == "image"]
    out = T.model_results_for(rd, t, runs)
    assert len(out) == len(runs)
    alpha = next(o for o in out if o["run"] == "fake-alpha")
    assert alpha["raw_text"] and alpha["correct"] in (True, False) and alpha["score"] is not None and not alpha["is_mock"]
    mock = next(o for o in out if o["is_mock"])  # flagged so the app can label it
    assert mock["kind"] == "mock"


def test_model_results_for_missing_response(rd):
    t = rd.tasks[0].model_copy(update={"task_id": "t-not-in-run"})
    out = T.model_results_for(rd, t, [r for r in rd.runs if r.condition == "image"][:1])
    assert out[0]["raw_text"] is None and out[0]["correct"] is None and out[0]["score"] is None


def test_tables_on_empty_run(tmp_path):
    rd = load_run(tmp_path)
    assert T.leaderboard_df(T.runs_for(rd)).empty and T.task_table(rd).empty
    assert T.condition_matrix([]).empty and T.by_fault_matrix([]).empty
