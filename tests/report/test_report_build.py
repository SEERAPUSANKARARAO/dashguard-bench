"""build_report end to end: baselines only, mock isolation, fake real runs, missing inputs, determinism."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from dashguard.report import build_report

MOCK_NAME = "mock-zzz-vlm"
MOCK_BANNER = "MOCK RUNS: pipeline plumbing check only, not model results"


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def split_html(html: str) -> tuple[str, str]:
    """(main part, appendix part) of the page. The appendix is the section with id appendix-mock."""
    k = html.find('<section id="appendix-mock"')
    if k < 0:
        k = html.find('id="appendix-mock"')
    return (html, "") if k < 0 else (html[:k], html[k:])


def strip_css(html: str) -> str:
    return re.sub(r"<style.*?</style>", "", html, flags=re.S)


def split_md(md: str) -> tuple[str, str]:
    k = md.find("## Appendix: mock runs")
    return (md, "") if k < 0 else (md[:k], md[k:])


def section_ids(html: str) -> list[str]:
    return re.findall(r'<section[^>]*id="([^"]+)"', html)


# --------------------------------------------------------------------------- baselines only
def test_baselines_only_outputs_exist_and_are_self_contained(base_built):
    run, index = base_built
    assert index == run / "report" / "index.html"
    assert (run / "report" / "report.md").is_file()
    figs = sorted((run / "report" / "figures").glob("*.svg"))
    assert len(figs) >= 4 and all(f.read_text().lstrip().startswith(("<?xml", "<svg")) for f in figs)
    html = read(index)
    assert "<script" not in html.lower()
    assert not re.search(r'(?:src|srcset)\s*=\s*["\']https?:', html)
    assert not re.search(r'url\(\s*["\']?https?:', html)
    assert "@import" not in html
    assert "data:image/" in html  # base64 thumbnails in the gallery
    assert html.count("<svg") >= 4  # figures are inline


def test_baselines_only_sections_and_not_run_panels(base_built):
    run, index = base_built
    html = read(index)
    ids = section_ids(html)
    assert ids[:2] == ["summary", "problem"]
    for s in ("dataset", "validation", "results", "findings", "limits", "declarations"):
        assert s in ids
    assert "appendix-mock" not in ids
    assert html.count('class="notrun"') >= 3
    low = html.lower()
    for what in ("independent validation", "mutation testing", "human review"):
        assert what in low
    assert "not run yet" in low
    md = read(run / "report" / "report.md")
    assert "NOT RUN YET" in md and "Appendix: mock runs" not in md


def test_baselines_only_has_no_invented_model_numbers(base_built):
    run, index = base_built
    md = read(run / "report" / "report.md")
    assert "real model runs: 0" in md
    assert "fake-alpha" not in md
    # baselines are reference rows and are labelled as such
    assert "(baseline)" in md
    assert "no real model run" in md.lower()


def test_problem_section_cites_the_aws_case(base_built):
    run, index = base_built
    html, md = read(index), read(run / "report" / "report.md")
    for text in (html, md):
        assert "802" in text and "72" in text and "1%" in text
        assert "aws.amazon.com/blogs/machine-learning/how-an-aws-team-detects-dashboard-content-failures" in text


# --------------------------------------------------------------------------- mock isolation (integrity rule)
def test_mock_run_never_in_main_sections_html(full_built):
    run, index = full_built
    main, appendix = split_html(read(index))
    assert appendix, "mock appendix must be present when a mock run exists"
    for needle in (MOCK_NAME, "[MOCK]", "mock__", "is_mock"):
        assert needle not in main, f"{needle!r} leaked into the main sections"
    assert "mock" not in strip_css(main).lower().replace("appendix: mock runs", "").replace("appendix-mock", "")  # only the nav link may say mock
    assert MOCK_NAME in appendix and MOCK_BANNER in appendix
    assert section_ids(read(index))[-1] == "appendix-mock"


def test_mock_run_never_in_main_sections_markdown(full_built):
    run, _ = full_built
    main, appendix = split_md(read(run / "report" / "report.md"))
    assert appendix and MOCK_BANNER in appendix and MOCK_NAME in appendix
    assert "mock" not in main.lower().replace("mock runs, if any, appear only in the labelled appendix", "")


def test_mock_run_never_in_figures(full_built):
    run, _ = full_built
    for f in (run / "report" / "figures").glob("*.svg"):
        text = read(f).lower()
        assert "mock" not in text, f.name


def test_mock_numbers_not_in_leaderboard_or_findings(full_built):
    run, _ = full_built
    md = read(run / "report" / "report.md")
    main, _ = split_md(md)
    mock_metrics = json.loads(read(run / "results" / f"mock__{MOCK_NAME}__image" / "metrics.json"))
    assert mock_metrics["runs"] == [] and len(mock_metrics["mock_runs"]) == 1
    m = mock_metrics["mock_runs"][0]
    assert m["is_mock"] is True
    findings = main[main.find("## Findings"):main.find("## Limitations")]
    assert findings and MOCK_NAME not in findings and "mock" not in findings.lower()
    board = main[main.find("### Leaderboard"):main.find("#### Accuracy with 95% intervals")]
    assert board.count("\n| ") >= 4  # models and baselines
    assert MOCK_NAME not in board


def test_only_mock_runs_leaves_main_sections_empty(base_run):
    """A run directory whose only evaluated run is the mock: results say 'not run yet', mock sits in the appendix."""
    from dashguard.cli import main as cli

    import shutil

    shutil.rmtree(base_run / "results")
    cli(["eval", "--out", str(base_run), "--provider", "mock", "--model", MOCK_NAME])
    html = read(build_report(base_run))
    main, appendix = split_html(html)
    assert MOCK_NAME not in main and MOCK_NAME in appendix
    assert "real model runs: 0" in read(base_run / "report" / "report.md")
    assert "No scored runs" in main or "No image-condition runs" in main or "not run yet" in main.lower()


# --------------------------------------------------------------------------- fake real runs
def test_full_run_has_all_sections_and_no_not_run_leaderboard(full_built):
    run, index = full_built
    html = read(index)
    ids = section_ids(html)
    assert ids == ["summary", "problem", "represent", "dataset", "validation", "results", "findings", "limits",
                   "declarations", "appendix-mock"]
    md = read(run / "report" / "report.md")
    assert "real model runs: 4" in md
    for s in ("### Leaderboard", "### Do the tasks need vision?", "### What kind of mistakes?", "### Example gallery"):
        assert s in md
    figs = {f.name for f in (run / "report" / "figures").glob("*.svg")}
    assert {"leaderboard.svg", "dataset_balance.svg", "validation_checks.svg"} <= figs or "leaderboard.svg" in figs
    assert any("visual" in n for n in figs), figs


def test_full_run_numbers_match_metrics_json(full_built):
    run, _ = full_built
    md = read(run / "report" / "report.md")
    m = json.loads(read(run / "results" / "file__fake-alpha__image" / "metrics.json"))["runs"][0]
    o = m["overall"]
    expect = f"{round(o['accuracy'] * 100)}% [{round(o['ci_low'] * 100)}–{round(o['ci_high'] * 100)}]"
    row = next(line for line in md.splitlines() if line.startswith("| fake-alpha |"))
    assert str(m["n_scored"]) in row and expect in row
    m2 = json.loads(read(run / "results" / "file__fake-beta__image" / "metrics.json"))["runs"][0]["overall"]
    row2 = next(line for line in md.splitlines() if line.startswith("| fake-beta |"))
    assert f"{round(m2['accuracy'] * 100)}%" in row2


def test_findings_are_templated_with_n_and_ci(full_built):
    run, _ = full_built
    md = read(run / "report" / "report.md")
    findings = md[md.find("## Findings"):md.find("## Limitations")]
    assert "95% CI" in findings
    assert re.search(r"\d+/\d+, 95% CI \d+–\d+%", findings)
    assert "fake-alpha" in findings


def test_declarations_list_models_prompt_and_claude_code(full_built):
    run, index = full_built
    md = read(run / "report" / "report.md")
    decl = md[md.find("## Declarations"):md.find("## Appendix")]
    assert "fake-alpha" in decl and "fake-beta" in decl
    assert "v1" in decl  # prompt version recorded in run_meta
    assert "Claude Code was used to develop the pipeline" in decl


def test_validation_section_shows_checks_rejections_mutation_repro_review(full_built):
    run, index = full_built
    md = read(run / "report" / "report.md")
    val = md[md.find("## Validation evidence"):md.find("## Model results")]
    for needle in ("pixel_rederivation", "schema_ok", "text_rederivation", "bar_tweaked_after_render", "95%",
                   "38", "40", "identical", "agree"):
        assert needle in val, needle
    assert "g99999-base-audit" in val  # the rejected task
    low = val.lower()
    assert "independen" in low  # independence explainer


def test_dataset_gallery_has_every_fault_type_with_plain_english_answer(full_built):
    run, index = full_built
    md = read(run / "report" / "report.md")
    gal = md[md.find("### Example gallery"):md.find("## Validation evidence")]
    for label in ("Value mismatch", "Label vs bar height", "Blank panel", "Status vs threshold", "Legend swap", "Clean"):
        assert label in gal, label
    assert "Faulty panel:" in gal and "internally consistent" in gal
    assert "{" not in gal and "None" not in gal


def test_limitations_and_reproduction_commands(full_built):
    run, _ = full_built
    md = read(run / "report" / "report.md")
    lim = md[md.find("## Limitations"):md.find("## Declarations")]
    assert "python -m dashguard build" in lim and "python -m dashguard report" in lim
    assert "synthetic" in lim.lower()


# --------------------------------------------------------------------------- everything missing / corrupt
def test_nonexistent_and_empty_directories_do_not_crash(tmp_path):
    for d in (tmp_path / "nope", tmp_path / "empty"):
        if d.name == "empty":
            d.mkdir()
        index = build_report(d)
        html = read(index)
        assert index == d / "report" / "index.html"
        assert (d / "report" / "report.md").is_file()
        assert "<script" not in html.lower()
        assert html.lower().count("not run yet") >= 3
        md = read(d / "report" / "report.md")
        assert "Appendix: mock runs" not in md
        # never invents numbers: no percentages or accuracy claims on an empty run
        assert not re.search(r"\b\d+% \[", md)
        assert "real model runs: 0" in md or "no real model run" in md.lower()


def test_only_dataset_without_results_or_validation(base_run):
    import shutil

    shutil.rmtree(base_run / "results")
    html = read(build_report(base_run))
    assert "No scored runs" in html or "No image-condition runs" in html
    assert 'id="dataset"' in html


def test_corrupt_inputs_are_tolerated(full_run):
    (full_run / "results" / "file__fake-alpha__image" / "metrics.json").write_text("{not json")
    (full_run / "validation_mutation.json").write_text("[]")
    (full_run / "repro.json").write_text('"a string"')
    (full_run / "human_review" / "review.csv").write_text("garbage\n\x00\x01")
    (full_run / "dataset" / "rejected.json").write_text("null")
    (full_run / "dataset" / "manifest.json").write_text("{}")
    some = next((full_run / "dataset" / "validation").glob("*.json"))
    some.write_text("{}")
    index = build_report(full_run)
    html = read(index)
    assert "</html>" in html
    main, appendix = split_html(html)
    assert MOCK_NAME not in main


def test_missing_image_files_still_build(base_run):
    for p in list((base_run / "dataset" / "images").glob("*.png"))[:5]:
        p.unlink()
    assert "</html>" in read(build_report(base_run))


# --------------------------------------------------------------------------- determinism and idempotence
def test_build_is_deterministic(full_run):
    a = build_report(full_run)
    md1, html1 = read(full_run / "report" / "report.md"), read(a)
    svgs1 = {f.name: read(f) for f in (full_run / "report" / "figures").glob("*.svg")}
    b = build_report(full_run)
    assert a == b
    assert read(full_run / "report" / "report.md") == md1
    assert read(b) == html1
    assert {f.name: read(f) for f in (full_run / "report" / "figures").glob("*.svg")} == svgs1


def test_stale_figures_are_removed_on_rebuild(full_run):
    build_report(full_run)
    stale = full_run / "report" / "figures" / "stale.svg"
    stale.write_text("<svg/>")
    build_report(full_run)
    assert not stale.exists()


def test_report_dir_is_the_only_thing_written(base_run):
    def snapshot() -> dict:
        return {str(p.relative_to(base_run)): p.stat().st_mtime_ns
                for p in base_run.rglob("*") if p.is_file() and "report" not in p.relative_to(base_run).parts[:1]}

    before = snapshot()
    build_report(base_run)
    assert snapshot() == before
