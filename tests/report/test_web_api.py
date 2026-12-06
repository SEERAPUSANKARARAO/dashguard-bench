"""DashGuard Console payloads: answer-key hygiene, mock handling and data shape (no web framework needed)."""
import pytest

from dashguard.report.data import truth_fault_type
from dashguard.web import api


@pytest.fixture()
def ws(full_run):
    return api.Workspace(full_run.parent)


@pytest.fixture()
def rd(ws, full_run):
    return ws.get(full_run.name)


def _faulty_audit(rd):
    return next(t for t in rd.audits if (truth_fault_type(t) or "none") != "none")


def test_runs_payload_lists_run(ws, full_run):
    runs = api.runs_payload(ws)
    assert [r["id"] for r in runs] == [full_run.name]
    r = runs[0]
    assert r["n_tasks"] > 0 and r["tier"] in ("standard", "hard") and r["has_mock"] is True


@pytest.mark.parametrize("bad", ["", "..", "../x", "a/b", ".hidden", "x" * 80, "ok name"])
def test_run_ids_are_validated(ws, bad):
    with pytest.raises(api.NotFound):
        ws.run_dir(bad)


def test_unknown_run_is_not_found(ws):
    with pytest.raises(api.NotFound):
        ws.get("nope")


def test_task_list_hides_the_answer_key_by_default(rd):
    d = api.tasks_payload(rd, limit=100)
    assert d["total"] == len(rd.tasks)
    for it in d["items"]:
        assert "fault" not in it and "variant" not in it
    assert "fault" not in d["facets"] and "variant" not in d["facets"]


def test_task_list_filtering_by_answer_needs_spoilers(rd):
    with pytest.raises(api.BadRequest):
        api.tasks_payload(rd, fault=["value_mismatch"])
    with pytest.raises(api.BadRequest):
        api.tasks_payload(rd, variant=["base"])
    d = api.tasks_payload(rd, fault=["value_mismatch"], spoilers=True, limit=100)
    assert d["total"] > 0 and all(it["fault"] == "Value mismatch" for it in d["items"])


def test_task_list_paging_and_search(rd):
    first = api.tasks_payload(rd, limit=5)
    second = api.tasks_payload(rd, offset=5, limit=5)
    assert len(first["items"]) == 5 and first["items"][0]["id"] != second["items"][0]["id"]
    assert first["ids"] == [t.task_id for t in rd.tasks]
    needle = rd.tasks[3].task_id[:6]
    hit = api.tasks_payload(rd, q=needle)
    assert any(it["id"] == rd.tasks[3].task_id for it in hit["items"])
    assert api.tasks_payload(rd, limit=10_000)["limit"] == api.MAX_PAGE


def test_hidden_task_detail_has_no_answer_material(rd):
    t = _faulty_audit(rd)
    d = api.task_payload(rd, t.task_id)
    assert d["revealed"] is False
    for k in ("answer", "evidence_text", "fault", "boxes", "validation", "models", "variant"):
        assert k not in d
    # the question lists every fault type as an option, so look for what is specific to THIS task's fault
    rest = repr({k: v for k, v in d.items() if k != "question"}).lower()
    assert str(truth_fault_type(t)).lower() not in rest
    assert (t.fault.widget_title or "").lower() not in rest
    assert d["question"] and d["image"]["width"] > 0


def test_unrevealed_audit_hides_fault_type_correlated_fields(rd):
    """Red-team E1/E2: an audit's evidence class ("text" is exactly value_mismatch) and capability tags
    predict its fault type, so they are served only with the answer key."""
    audits = list(rd.audits)
    assert audits
    cards = {c["id"]: c for c in api.tasks_payload(rd, limit=api.MAX_PAGE)["items"]}
    for t in audits:
        assert "evidence" not in cards[t.task_id]
        d = api.task_payload(rd, t.task_id)
        assert "evidence" not in d and "capabilities" not in d
        r = api.task_payload(rd, t.task_id, reveal=True)
        assert r["evidence"] == t.visual_dependence and r["capabilities"]
    # spoiler mode is the explicit opt-in for lists
    sp = {c["id"]: c for c in api.tasks_payload(rd, limit=api.MAX_PAGE, spoilers=True)["items"]}
    assert all(sp[t.task_id]["evidence"] == t.visual_dependence for t in audits)


def test_probe_cards_keep_their_skill_tags(rd):
    """A probe's evidence class describes the skill, not its answer, so it stays visible."""
    probe = next(t for t in rd.probes)
    assert api.task_payload(rd, probe.task_id)["evidence"] == probe.visual_dependence
    card = next(c for c in api.tasks_payload(rd, limit=api.MAX_PAGE)["items"] if c["id"] == probe.task_id)
    assert card["evidence"] == probe.visual_dependence


def test_revealed_task_detail_localises_the_fault(rd):
    t = _faulty_audit(rd)
    d = api.task_payload(rd, t.task_id, reveal=True)
    assert d["revealed"] is True and d["answer"] and d["evidence_text"]
    assert d["fault"]["type"] and d["fault"]["widget"]
    fault_boxes = [b for b in d["boxes"] if b["role"] == "fault"]
    assert len(fault_boxes) == 1
    x0, y0, x1, y1 = fault_boxes[0]["bbox"]
    assert 0 <= x0 < x1 <= d["image"]["width"] and 0 <= y0 < y1 <= d["image"]["height"]
    assert isinstance(d["validation"], list) and isinstance(d["models"], list)


def test_probe_reveal_has_answer_but_no_fault_box(rd):
    t = rd.probes[0]
    d = api.task_payload(rd, t.task_id, reveal=True)
    assert d["answer"] and d["fault"] is None and d["boxes"] == []


def test_task_navigation_and_unknown_task(rd):
    ids = [t.task_id for t in rd.tasks]
    d = api.task_payload(rd, ids[1])
    assert d["prev"] == ids[0] and d["next"] == ids[2] and d["index"] == 1 and d["total"] == len(ids)
    with pytest.raises(api.NotFound):
        api.task_payload(rd, "does-not-exist")
    with pytest.raises(api.NotFound):
        api.media_path(rd, "does-not-exist")


def test_models_exclude_mock_runs_unless_asked(rd):
    plain = api.models_payload(rd)
    assert not any(r["mock"] for r in plain["runs"])
    assert not any("mock" in r["label"].lower() for r in plain["runs"])
    with_mock = api.models_payload(rd, include_mock=True)
    assert any(r["mock"] for r in with_mock["runs"])


def test_models_payload_shape(rd):
    m = api.models_payload(rd)
    names = {r["name"] for r in m["runs"]}
    assert {"fake-alpha", "fake-beta"} <= names
    alpha = next(e for e in m["conditions"]["entities"] if e["name"] == "fake-alpha")
    assert set(alpha["conditions"]) == {"image", "text_layer", "question_only"}
    fault = m["matrices"]["fault"]
    assert fault["rows"] and fault["cols"]
    for row in fault["rows"]:
        for col in fault["cols"]:
            cell = fault["cells"][row["key"]][col["id"]]
            assert cell is None or (0 <= cell["rate"] <= 1 and cell["n"] > 0)
    img = next(r for r in m["runs"] if r["name"] == "fake-alpha" and r["condition"] == "image")
    assert 0 <= img["overall"]["lo"] <= img["overall"]["rate"] <= img["overall"]["hi"] <= 1
    assert all(f["text"] for f in m["findings"])


def test_proof_payload_reports_the_evidence(rd):
    p = api.proof_payload(rd)
    assert p["validation"]["n_total"] > 0 and p["validation"]["checks"]
    assert p["mutation"]["n_caught"] <= p["mutation"]["n_mutants"] and p["mutation"]["by_kind"]
    assert p["repro"]["identical"] in (True, False)
    assert p["review"] is not None and len(p["integrity"]) >= 4


def test_overview_lists_the_evidence_and_a_hero(rd):
    o = api.overview_payload(rd)
    names = [c["name"] for c in o["checklist"]]
    assert "Independent validation" in names and "Every model call answered" in names
    assert o["hero"] and api.task_payload(rd, o["hero"]["task_id"])["family"] == "audit"
    assert o["counts"]["tasks"] == len(rd.tasks)


def test_exports(rd):
    rows = api.export_rows(rd, "leaderboard")
    assert rows and {"model", "condition", "accuracy", "ci_low", "ci_high"} <= set(rows[0])
    assert not any(r["model"].startswith("mock") for r in rows)
    plain = api.export_rows(rd, "tasks")
    assert "fault_type" not in plain[0] and "variant" not in plain[0]
    assert "fault_type" in api.export_rows(rd, "tasks", spoilers=True)[0]
    with pytest.raises(api.BadRequest):
        api.export_rows(rd, "secrets")


def test_thumbnail_is_a_small_jpeg(rd):
    t = rd.tasks[0]
    data = api.make_thumbnail(api.media_path(rd, t.task_id), 320)
    assert data[:2] == b"\xff\xd8" and len(data) < 80_000
