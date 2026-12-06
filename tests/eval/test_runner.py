from __future__ import annotations

import hashlib
import inspect
import json
import re
import threading
from datetime import datetime

import pytest

from dashguard.eval import runner as runner_module
from dashguard.eval.parsing import parse_answer
from dashguard.eval.prompts import PROMPT_VERSION, build_prompt, prompt_sha256
from dashguard.eval.providers import Provider, ProviderConfigError, ProviderRequest, ProviderResult, get_provider
from dashguard.eval.runner import (
    export_prompt_pack,
    export_text_layer_pack,
    import_answers,
    load_items,
    run_dir_name,
    run_eval,
)
from dashguard.eval.scoring import score_responses
from dashguard.io import read_jsonl
from dashguard.models import BlindItem, ModelResponse, Task, to_blind_item

from .fixtures import fixture_tasks, write_dataset

N = len(fixture_tasks())


@pytest.fixture(scope="module")
def dataset(tmp_path_factory):
    return write_dataset(tmp_path_factory.mktemp("ds"))


@pytest.fixture()
def blind(dataset):
    return dataset / "blind"


class Recorder(Provider):
    """Real-provider stand-in that records every request and can fail on chosen tasks."""

    name = "rec"
    is_mock = False

    def __init__(self, fail_ids=(), config_error=False):
        self.requests: list[ProviderRequest] = []
        self.fail_ids = set(fail_ids)
        self.config_error = config_error
        self._lock = threading.Lock()

    def prepare(self):
        if self.config_error:
            raise ProviderConfigError("no key: set REC_API_KEY")

    def complete(self, request, model):
        with self._lock:
            self.requests.append(request)
        if request.item.task_id in self.fail_ids:
            raise RuntimeError("boom " + request.item.task_id)
        if request.item.answer_kind.value == "audit":
            text = '{"consistent": true, "fault_type": "none", "faulty_widget": null, "faulty_element": null}'
        elif request.item.options:
            text = json.dumps({"answer": request.item.options[0]})
        else:
            text = '{"answer": 1}'
        return ProviderResult(text, 10, 3)

    @property
    def called(self):
        return [r.item.task_id for r in self.requests]


def read_rows(path):
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def run(blind, tmp_path, provider, name="r", **kw):
    kw.setdefault("concurrency", 1)
    kw.setdefault("show_progress", False)
    return run_eval(blind, provider, "model-x", tmp_path / name, **kw)


# ------------------------------------------------------------------ happy path
def test_run_records_every_field_the_contract_requires(blind, tmp_path):
    rec = Recorder()
    path = run(blind, tmp_path, rec)
    assert path.name == "responses.jsonl"
    rows = [ModelResponse.model_validate(r) for r in read_rows(path)]
    assert [r.task_id for r in rows] == [t.task_id for t in fixture_tasks()]  # dataset order
    items = {i.task_id: i for i in load_items(blind)}
    for r in rows:
        item = items[r.task_id]
        assert (r.provider, r.model_id, r.condition, r.is_mock) == ("rec", "model-x", "image", False)
        assert r.prompt_version == PROMPT_VERSION == "v1"
        assert r.prompt_sha256 == prompt_sha256(build_prompt(item))
        assert r.image_sha256 == hashlib.sha256((blind / item.image).read_bytes()).hexdigest()
        assert r.temperature == 0.0 and r.max_tokens > 0
        assert r.parse_ok and r.parsed and r.error is None and r.raw_text
        assert r.input_tokens == 10 and r.output_tokens == 3 and r.latency_s is not None and r.latency_s >= 0
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00", r.timestamp)
        datetime.fromisoformat(r.timestamp)
    meta = json.loads((path.parent / "run_meta.json").read_text())
    assert meta["provider"] == "rec" and meta["model_id"] == "model-x" and meta["condition"] == "image"
    assert meta["prompt_version"] == "v1" and len(meta["prompt_template_sha256"]) == 64
    assert meta["image_size"] == [32, 20] and meta["n_items"] == N and meta["finished_at"]
    assert meta["n_responses"] == N and meta["n_errors"] == 0


def test_mock_run_is_flagged_and_flows_through_scoring_and_metrics(blind, dataset, tmp_path):
    path = run_eval(blind, "mock", "mock-v1", tmp_path / "m", concurrency=3, show_progress=False,
                    provider_kwargs={"truth": dataset / "tasks.jsonl", "seed": 5})
    rows = [ModelResponse.model_validate(r) for r in read_rows(path)]
    assert len(rows) == N and all(r.is_mock and r.provider == "mock" for r in rows)
    out = score_responses(dataset / "tasks.jsonl", path, tmp_path / "scores")
    metrics = json.loads((out / "metrics.json").read_text())
    assert metrics["runs"] == [] and len(metrics["mock_runs"]) == 1  # mock never lands in 'runs'
    run_ = metrics["mock_runs"][0]
    assert run_["label"] == "mock/mock-v1/image [MOCK]" and run_["n_scored"] == N
    assert 0.0 <= run_["overall"]["accuracy"] <= 1.0
    assert len((out / "scores.jsonl").read_text().splitlines()) == N


def test_limit_takes_the_first_n_items(blind, tmp_path):
    rec = Recorder()
    path = run(blind, tmp_path, rec, limit=4)
    assert len(read_rows(path)) == 4 and rec.called == [t.task_id for t in fixture_tasks()[:4]]


def test_concurrency_gives_the_same_results_in_the_same_order(blind, dataset, tmp_path):
    kw = {"truth": dataset / "tasks.jsonl", "seed": 9}
    a = run_eval(blind, "mock", "m", tmp_path / "a", concurrency=1, show_progress=False, provider_kwargs=kw)
    b = run_eval(blind, "mock", "m", tmp_path / "b", concurrency=6, show_progress=False, provider_kwargs=kw)
    key = lambda p: [(r["task_id"], r["raw_text"], r["prompt_sha256"]) for r in read_rows(p)]  # noqa: E731
    assert key(a) == key(b) and len(key(a)) == N


# ------------------------------------------------------------------ failures and resume
def test_a_failing_call_is_recorded_and_never_crashes_the_run(blind, tmp_path):
    bad = {"g1-base-audit", "g3-probe0-status_count"}
    path = run(blind, tmp_path, Recorder(fail_ids=bad), concurrency=3)
    rows = {r["task_id"]: r for r in read_rows(path)}
    assert len(rows) == N
    for tid in bad:
        assert rows[tid]["error"].startswith("RuntimeError: boom") and rows[tid]["raw_text"] == ""
        assert rows[tid]["parse_ok"] is False
    assert sum(r["error"] is not None for r in rows.values()) == 2
    meta = json.loads((path.parent / "run_meta.json").read_text())
    assert meta["n_errors"] == 2


def test_resume_reruns_only_missing_or_errored_tasks(blind, tmp_path):
    bad = {"g1-base-audit", "g3-probe0-status_count"}
    path = run(blind, tmp_path, Recorder(fail_ids=bad))
    rec2 = Recorder()
    run(blind, tmp_path, rec2)
    assert sorted(rec2.called) == sorted(bad)
    rows = read_rows(path)
    assert len(rows) == N and all(r["error"] is None for r in rows)
    assert len({r["task_id"] for r in rows}) == N  # no duplicates after resume
    rec3 = Recorder()
    run(blind, tmp_path, rec3)
    assert rec3.called == []  # everything done: zero provider calls


def test_resume_after_partial_file_and_corrupt_trailing_line(blind, tmp_path):
    path = run(blind, tmp_path, Recorder(), limit=5)
    with path.open("a") as f:
        f.write('{"task_id": "g1-bas')  # a line cut off by a crash
    rec = Recorder()
    run(blind, tmp_path, rec)
    assert len(rec.called) == N - 5
    rows = read_rows(path)
    assert len(rows) == N and [r["task_id"] for r in rows] == [t.task_id for t in fixture_tasks()]


def test_resume_false_starts_afresh(blind, tmp_path):
    run(blind, tmp_path, Recorder(), limit=3)
    rec = Recorder()
    path = run(blind, tmp_path, rec, resume=False, limit=2)
    assert len(rec.called) == 2 and len(read_rows(path)) == 2


def test_out_dir_with_another_run_is_refused(blind, tmp_path):
    run(blind, tmp_path, Recorder(), limit=2)
    with pytest.raises(ValueError, match="another run"):
        run_eval(blind, Recorder(), "other-model", tmp_path / "r", concurrency=1, show_progress=False)
    with pytest.raises(ValueError, match="another run"):
        run(blind, tmp_path, Recorder(), condition="question_only")


def test_configuration_errors_abort_before_any_call(blind, tmp_path):
    rec = Recorder(config_error=True)
    with pytest.raises(ProviderConfigError, match="REC_API_KEY"):
        run(blind, tmp_path, rec)
    assert rec.requests == []


def test_missing_image_is_recorded_as_an_error(blind, tmp_path):
    (blind / "images" / "g1.png").rename(blind / "images" / "g1.moved")
    try:
        path = run(blind, tmp_path, Recorder())
    finally:
        (blind / "images" / "g1.moved").rename(blind / "images" / "g1.png")
    rows = {r["task_id"]: r for r in read_rows(path)}
    assert "image not found" in rows["g1-clean_twin-audit"]["error"]
    assert rows["g1-base-audit"]["error"] is None


def test_unparseable_reply_is_kept_raw_with_parse_ok_false(blind, tmp_path):
    class Chatty(Recorder):
        def complete(self, request, model):
            return ProviderResult("I would rather not say, honestly, because the picture is just so very dense.")

    rows = read_rows(run(blind, tmp_path, Chatty(), limit=3))
    assert all(r["parse_ok"] is False and r["parsed"] is None and r["error"] is None and r["raw_text"] for r in rows)


# ------------------------------------------------------------------ conditions
def test_image_condition_sends_the_blind_image_bytes(blind, tmp_path):
    rec = Recorder()
    run(blind, tmp_path, rec, limit=3)
    for req in rec.requests:
        assert req.condition == "image" and req.image == (blind / req.item.image).read_bytes()
        assert req.media_type == "image/png"


def test_question_only_sends_no_image_and_records_no_image_hash(blind, tmp_path):
    rec = Recorder()
    path = run(blind, tmp_path, rec, condition="question_only", limit=6)
    assert all(r.image is None and r.condition == "question_only" for r in rec.requests)
    assert all("No image is attached" in r.prompt for r in rec.requests)
    assert all(r["image_sha256"] == "" and r["condition"] == "question_only" for r in read_rows(path))


def test_text_layer_condition_sends_no_image_but_the_layer(dataset, tmp_path):
    pack = export_text_layer_pack(dataset, tmp_path / "tl")
    rec = Recorder()
    path = run_eval(pack, rec, "model-x", tmp_path / "t", condition="text_layer", concurrency=1,
                    show_progress=False, limit=4)
    assert all(r.image is None and "TEXT LAYER (begin)" in r.prompt and "PANEL: " in r.prompt for r in rec.requests)
    assert all(r["image_sha256"] == "" for r in read_rows(path))


def test_unknown_condition_rejected(blind, tmp_path):
    with pytest.raises(ValueError):
        run(blind, tmp_path, Recorder(), condition="video")


# ------------------------------------------------------------------ leakage: providers only ever get BlindItem data
def test_provider_requests_are_built_only_from_blind_items(blind, dataset, tmp_path):
    rec = Recorder()
    run(blind, tmp_path, rec)
    tasks = {t.task_id: t for t in read_jsonl(dataset / "tasks.jsonl", Task)}
    assert len(rec.requests) == N
    for req in rec.requests:
        assert set(vars(req)) == {"item", "prompt", "condition", "image", "media_type"}
        assert type(req.item) is BlindItem and not isinstance(req.item, Task)
        assert set(req.item.model_dump()) == {"task_id", "image", "question", "answer_kind", "options"}
        assert req.prompt == build_prompt(to_blind_item(tasks[req.item.task_id]))
        blob = json.dumps({"item": req.item.model_dump(mode="json"), "prompt": req.prompt})
        t = tasks[req.item.task_id]
        for hidden in ("FAULT-DETAIL-XYZ", "w-hidden-id", "true_value", "shown_value", "widget_aliases"):
            assert hidden not in blob
        if t.family == "audit":
            truth = t.answer.value
            for f in ("faulty_widget", "faulty_element"):
                if truth.get(f):
                    assert truth[f] not in blob, (t.task_id, f)
        else:
            # the reference value itself must not be handed over (options legitimately list it)
            if t.answer.kind.value in ("number", "count") and not t.answer.options:
                assert f"answer\": {t.answer.value}" not in blob


def test_runner_module_cannot_touch_hidden_truth():
    src = inspect.getsource(runner_module)
    assert not re.search(r"\bTask\b", src) and "tasks.jsonl" not in src
    assert "FaultRecord" not in src and "AnswerSpec" not in src


def test_a_task_object_cannot_be_passed_to_the_runner_path(blind, tmp_path):
    with pytest.raises(TypeError):
        build_prompt(fixture_tasks()[0])


# ------------------------------------------------------------------ out-of-band runs via the file provider
def test_prompt_pack_and_import_answers_roundtrip(blind, dataset, tmp_path):
    prompts = export_prompt_pack(blind, tmp_path / "prompts.jsonl")
    rows = read_rows(prompts)
    assert len(rows) == N and rows[0]["prompt_sha256"] == prompt_sha256(rows[0]["prompt"])
    assert all(r["image"].startswith(str(blind)) for r in rows) and "FAULT-DETAIL" not in prompts.read_text()
    # an "annotator" answers every task using the prompts, then the answers are imported
    mock = get_provider("mock", truth=dataset / "tasks.jsonl", profile="perfect", format_error_rate=0.0, seed=2)
    items = {i.task_id: i for i in load_items(blind)}
    answers = []
    for r in rows[:-2]:  # leave two tasks unanswered on purpose
        item = items[r["task_id"]]
        res = mock.complete(ProviderRequest(item=item, prompt=r["prompt"]), "x")
        answers.append({"task_id": r["task_id"], "raw_text": res.text})
    write_jsonl_raw(tmp_path / "answers.jsonl", answers)
    path = import_answers(tmp_path / "answers.jsonl", blind, "claude-code-run", tmp_path / "imp")
    got = [ModelResponse.model_validate(r) for r in read_rows(path)]
    assert len(got) == N and all(r.provider == "file" and not r.is_mock and r.model_id == "claude-code-run" for r in got)
    errors = [r for r in got if r.error]
    assert len(errors) == 2 and all("no imported answer" in r.error for r in errors)
    out = score_responses(dataset / "tasks.jsonl", path, tmp_path / "sc")
    metrics = json.loads((out / "metrics.json").read_text())
    assert [r["label"] for r in metrics["runs"]] == ["file/claude-code-run/image"] and not metrics["mock_runs"]
    assert metrics["runs"][0]["api_error_rate"]["k"] == 2
    # supplying the two missing answers later and resuming only runs those two
    write_jsonl_raw(tmp_path / "answers2.jsonl", answers + [
        {"task_id": r["task_id"], "raw_text": '{"answer": 1}'} for r in rows[-2:]])
    import_answers(tmp_path / "answers2.jsonl", blind, "claude-code-run", tmp_path / "imp")
    assert all(r["error"] is None for r in read_rows(path))


def write_jsonl_raw(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")


def test_load_items_errors(tmp_path):
    with pytest.raises(FileNotFoundError, match="questions.jsonl"):
        load_items(tmp_path)


def test_run_dir_name_is_filesystem_safe():
    assert run_dir_name("anthropic", "claude-opus-5-5", "image") == "anthropic__claude-opus-5-5__image"
    assert "/" not in run_dir_name("baseline:always_consistent", "a/b c", "text_layer")


def test_parsed_field_matches_parse_answer(blind, tmp_path):
    path = run(blind, tmp_path, Recorder(), limit=8)
    items = {i.task_id: i for i in load_items(blind)}
    for r in read_rows(path):
        assert r["parsed"] == parse_answer(r["raw_text"], items[r["task_id"]])
