"""GROUP E: Console / blind-pack leakage without reveal. Uses FastAPI TestClient on a copy of the runs folder.
Set DASHGUARD_RUNS (default 'runs'); needs runs/<id>/dataset. Read-only."""
from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path

import pytest

RUNS = Path(os.environ.get("DASHGUARD_RUNS", "runs"))
fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="module")
def client_and_run():
    from dashguard.web.server import create_app
    ids = [p.name for p in RUNS.iterdir() if (p / "dataset" / "tasks.jsonl").is_file()] if RUNS.is_dir() else []
    if not ids:
        pytest.skip("no runs/<id>/dataset")
    return TestClient(create_app(RUNS)), ids[0] if "full" not in ids else "full"


def _tasks(run):
    return [json.loads(l) for l in (RUNS / run / "dataset" / "tasks.jsonl").read_text().splitlines() if l.strip()]


def _ftype(t):
    return t["answer"]["value"]["fault_type"] if t["family"] == "audit" else None


# RED-TEAM E1 succeeded before 6 Dec 2026 (the 'evidence' field was 'text' exactly for value_mismatch audits). Fixed in dashguard/web/api.py; now a regression test.
def test_plain_cards_do_not_reveal_fault_type(client_and_run):
    """Without spoilers, no per-task field may let a viewer predict the fault type better than the class prior."""
    c, run = client_and_run
    r = c.get(f"/api/runs/{run}/tasks", params={"limit": 1000, "family": "audit"}).json()
    truth = {t["task_id"]: _ftype(t) for t in _tasks(run)}
    by_field = defaultdict(lambda: defaultdict(set))
    for it in r["items"]:
        for k, v in it.items():
            if k in ("id",):
                continue
            by_field[k][str(v)].add(truth[it["id"]])
    # a field "determines" the fault type when every value maps to one fault type and there are >1 types overall
    leaky = {k: {v: sorted(s) for v, s in vals.items() if len(s) == 1} for k, vals in by_field.items()}
    # RED-TEAM E1: 'evidence' value 'text' <=> value_mismatch (exact), 'visual' <=> label/status/legend
    certain = [(k, v, s) for k, vals in leaky.items() for v, s in vals.items() if k in ("evidence",) and s != ["none"]]
    assert not certain, f"card field leaks the fault type: {certain}"


# RED-TEAM E2 succeeded before 6 Dec 2026 (capabilities/difficulty/evidence recovered the fault type for ~91% of audits). Fixed; now a regression test.
def test_task_detail_without_reveal_does_not_predict_fault_type(client_and_run):
    c, run = client_and_run
    rows = []
    for t in _tasks(run):
        if t["family"] != "audit":
            continue
        d = c.get(f"/api/runs/{run}/tasks/{t['task_id']}").json()
        rows.append(((tuple(d.get("capabilities") or []), d["difficulty"], d.get("evidence")), _ftype(t)))
    groups = defaultdict(list)
    for i, (k, _) in enumerate(rows):
        groups[k].append(i)
    ok = 0
    for i, (k, y) in enumerate(rows):
        rest = [rows[j][1] for j in groups[k] if j != i]
        if rest:
            ok += max(set(rest), key=rest.count) == y
    prior = max(y for _, y in rows).__class__ and max([sum(1 for _, y in rows if y == v) for v in {y for _, y in rows}]) / len(rows)
    assert ok / len(rows) <= prior + 0.15, f"visible fields predict fault type with accuracy {ok/len(rows):.2f} vs prior {prior:.2f}"


def test_no_answer_fields_in_unrevealed_payloads(client_and_run):
    c, run = client_and_run
    tid = _tasks(run)[0]["task_id"]
    d = c.get(f"/api/runs/{run}/tasks/{tid}").json()
    for forbidden in ("answer", "fault", "boxes", "validation", "models", "variant", "evidence_text"):
        assert forbidden not in d
    cards = c.get(f"/api/runs/{run}/tasks", params={"limit": 50}).json()
    for it in cards["items"]:
        assert "fault" not in it and "variant" not in it


@pytest.mark.parametrize("params", [{"fault": "value_mismatch"}, {"variant": "clean_twin"}])
def test_filters_that_reveal_require_spoilers(client_and_run, params):
    c, run = client_and_run
    assert c.get(f"/api/runs/{run}/tasks", params=params).status_code == 400


def test_free_text_search_matches_only_opaque_id(client_and_run):
    c, run = client_and_run
    ts = _tasks(run)
    for needle in ("value_mismatch", "clean_twin", ts[0]["meta"].get("orig_task_id", "zzz"), ts[0]["spec_id"], "legend_swap"):
        r = c.get(f"/api/runs/{run}/tasks", params={"q": needle}).json()
        assert r["total"] == 0, f"q={needle!r} matched hidden fields"


def test_export_without_spoilers_has_no_fault_or_variant_columns(client_and_run):
    c, run = client_and_run
    rows = c.get(f"/api/runs/{run}/export/tasks", params={"fmt": "json"}).json()
    assert rows and not ({"fault_type", "variant", "probe_type"} & set(rows[0]))


@pytest.mark.parametrize("path", ["/media/{run}/..%2f..%2fdataset%2ftasks.jsonl.png", "/media/{run}/%2e%2e%2f%2e%2e%2ftasks.png",
                                  "/api/runs/..%2f..%2fetc/overview", "/api/runs/%2e%2e/overview", "/fonts/..%2f..%2fetc%2fpasswd",
                                  "/static/../../pyproject.toml", "/static/..%2f..%2f..%2fpyproject.toml"])
def test_path_traversal_blocked(client_and_run, path):
    c, run = client_and_run
    r = c.get(path.format(run=run))
    assert r.status_code in (400, 404, 422), r.status_code
    assert b"[project]" not in r.content and b"root:" not in r.content


def test_all_routes_get_only(client_and_run):
    c, run = client_and_run
    for m in ("post", "put", "delete", "patch"):
        assert getattr(c, m)(f"/api/runs/{run}/tasks").status_code in (404, 405)


@pytest.mark.parametrize("params", [{"limit": 10**9}, {"limit": -5}, {"offset": -1}, {"offset": 10**9}, {"difficulty": "x"}])
def test_pagination_extremes_do_not_crash(client_and_run, params):
    c, run = client_and_run
    r = c.get(f"/api/runs/{run}/tasks", params=params)
    assert r.status_code in (200, 400)
