"""Streamlit demo: smoke test with AppTest (no server, no browser) on a built run."""
from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parents[2] / "app" / "streamlit_app.py")
MOCK = "mock-zzz-vlm"


def run_app(run: Path, monkeypatch, timeout: int = 60) -> AppTest:
    monkeypatch.setenv("DASHGUARD_RUN", str(run))
    at = AppTest.from_file(APP, default_timeout=timeout)
    at.run()
    return at


def texts(at: AppTest) -> str:
    parts = []
    for kind in ("markdown", "caption", "text", "warning", "info", "success", "error", "code", "metric"):
        for el in getattr(at, kind, []):
            parts.append(str(getattr(el, "value", "")))
            parts.append(str(getattr(el, "label", "")))
    parts += [str(e.label) for e in at.expander]
    return "\n".join(parts)


def test_app_renders_full_run_without_exceptions(full_run_master, monkeypatch):
    at = run_app(full_run_master, monkeypatch)
    assert not at.exception, [e.value for e in at.exception]
    assert [t.label for t in at.tabs] == ["Overview", "Task browser", "Model comparison", "Validation"]
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Tasks"] == "51" and metrics["Real model runs"] == "4"
    assert metrics["Corrupted tasks caught"] == "38 / 40"
    assert "/" in metrics["Generated tasks passing every error-level check"]


def test_app_hides_mock_by_default_and_flags_it_when_shown(full_run_master, monkeypatch):
    at = run_app(full_run_master, monkeypatch)
    assert MOCK not in texts(at) and "[MOCK]" not in texts(at)
    box = next(c for c in at.checkbox if c.label.startswith("Show mock runs"))
    box.set_value(True).run()
    assert not at.exception
    t = texts(at)
    assert "MOCK RUNS: pipeline plumbing check only, not model results" in t
    assert "[MOCK]" in t or "MOCK" in t


def test_app_reveal_toggle_shows_plain_english_answer(full_run_master, monkeypatch):
    at = run_app(full_run_master, monkeypatch)
    assert not at.success  # nothing revealed up front
    tog = at.toggle[0]
    assert tog.label.startswith("Reveal")
    tog.set_value(True).run()
    assert not at.exception and at.success
    assert at.success[0].value and "None" not in at.success[0].value


def test_app_task_browser_shows_model_responses_and_validation(full_run_master, monkeypatch):
    at = run_app(full_run_master, monkeypatch)
    labels = [e.label for e in at.expander]
    assert any(l.startswith("fake-alpha") for l in labels) and any(l.startswith("fake-beta") for l in labels)
    assert not any("mock" in l.lower() for l in labels)
    assert any(d is not None for d in at.dataframe)  # validation checks table and task table


def test_app_on_baselines_only_run(base_run_master, monkeypatch):
    at = run_app(base_run_master, monkeypatch)
    assert not at.exception
    assert {m.label: m.value for m in at.metric}["Real model runs"] == "0"
    assert any("No validation reports" in i.value for i in at.info)


def test_app_with_missing_run_directory_shows_an_error(tmp_path, monkeypatch):
    at = run_app(tmp_path / "does-not-exist", monkeypatch)
    assert not at.exception
    assert any("Run directory not found" in e.value for e in at.error)


def test_app_with_empty_run_directory(tmp_path, monkeypatch):
    at = run_app(tmp_path, monkeypatch)
    assert not at.exception
    assert any("No dataset/tasks.jsonl" in w.value for w in at.warning)
