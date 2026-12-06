import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
for p in (HERE.parents[1], HERE):  # repo root (dashguard package) and this folder (report_fixtures)
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import report_fixtures as fx  # noqa: E402


@pytest.fixture(scope="session")
def base_run_master(tmp_path_factory) -> Path:
    """Tiny real dataset + baselines. Never modify; use ``base_run`` (a copy) in tests."""
    return fx.build_base(tmp_path_factory.mktemp("master") / "run")


@pytest.fixture()
def base_run(base_run_master, tmp_path) -> Path:
    return fx.clone(base_run_master, tmp_path / "run")


@pytest.fixture(scope="session")
def full_run_master(base_run_master, tmp_path_factory) -> Path:
    """Dataset + baselines + FAKE real runs (image/text_layer/question_only) + a second FAKE model +
    a MOCK run + validation/mutation/repro/review artefacts."""
    run = fx.clone(base_run_master, tmp_path_factory.mktemp("full") / "run")
    fx.fake_run(run, "fake-alpha", "image", lambda i, t: i % 4 != 0)
    fx.fake_run(run, "fake-alpha", "text_layer", lambda i, t: i % 3 == 0)
    fx.fake_run(run, "fake-alpha", "question_only", lambda i, t: i % 5 == 0)
    fx.fake_run(run, "fake-beta", "image", lambda i, t: i % 2 == 0)
    from dashguard.cli import main
    main(["eval", "--out", str(run), "--provider", "mock", "--model", "mock-zzz-vlm"])
    fx.add_validation(run)
    fx.add_mutation(run)
    fx.add_repro(run)
    fx.add_review(run)
    return run


@pytest.fixture()
def full_run(full_run_master, tmp_path) -> Path:
    return fx.clone(full_run_master, tmp_path / "run")


@pytest.fixture(scope="session")
def base_built(base_run_master, tmp_path_factory):
    """(run_dir, index.html path) of a report built once on the baselines-only dataset. Read only."""
    from dashguard.report import build_report

    run = fx.clone(base_run_master, tmp_path_factory.mktemp("basebuilt") / "run")
    return run, build_report(run)


@pytest.fixture(scope="session")
def full_built(full_run_master, tmp_path_factory):
    """(run_dir, index.html path) of a report built once on the full fake run. Read only."""
    from dashguard.report import build_report

    run = fx.clone(full_run_master, tmp_path_factory.mktemp("fullbuilt") / "run")
    return run, build_report(run)
