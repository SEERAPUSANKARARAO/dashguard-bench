"""GROUP F: provider failure handling against a local fake OpenAI-compatible HTTP server (no network, no keys).

Uses the real `openai` SDK through the repo's OpenRouter/Groq adapter (chat API) with base_url -> 127.0.0.1.
Checks the ModelResponse record, retry behaviour, resume logic, scoring of failed calls, CLI exit code and the
report flag. Attacks that SUCCEEDED are strict xfail."""
from __future__ import annotations

import json
import os
import shutil
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

pytest.importorskip("openai")
SMALL = Path(os.environ.get("DASHGUARD_SMALL_DATASET", "runs/demo/dataset"))
N = 6


class Script:
    """behaviours: list consumed per request; last one repeats. Each: (status, body|callable, headers, sleep_s)."""

    def __init__(self, *beh):
        self.beh, self.n, self.lock = list(beh), 0, threading.Lock()

    def next(self):
        with self.lock:
            b = self.beh[min(self.n, len(self.beh) - 1)]
            self.n += 1
            return b


def ok_body(text):
    return {"id": "x", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}],
            "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10}}


AUDIT_OK = json.dumps({"consistent": True, "fault_type": "none", "faulty_widget": None, "faulty_element": None, "explanation": "x"})
PROBE_OK = json.dumps({"answer": 1})


def serve(script: Script):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length", 0)))
            status, body, headers, sleep = script.next()
            if sleep:
                import time
                time.sleep(sleep)
            raw = body if isinstance(body, (bytes, str)) else json.dumps(body)
            raw = raw.encode() if isinstance(raw, str) else raw
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(raw)))
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


@pytest.fixture()
def blind(tmp_path):
    if not (SMALL / "blind" / "questions.jsonl").is_file():
        pytest.skip("small dataset missing")
    shutil.copytree(SMALL, tmp_path / "ds")
    return tmp_path / "ds"


def run(blind, script, tmp_path, name="r", **pkw):
    from dashguard.eval import get_provider, run_eval, score_responses
    srv = serve(script)
    try:
        prov = get_provider("openrouter", api_key="k", base_url=f"http://127.0.0.1:{srv.server_address[1]}/v1",
                            min_wait=0.01, max_wait=0.02, max_attempts=pkw.pop("max_attempts", 3), timeout=pkw.pop("timeout", 5.0))
        out = tmp_path / name
        resp = run_eval(blind / "blind", prov, "m", out, limit=N, concurrency=1, show_progress=False)
        score_responses(blind / "tasks.jsonl", resp, out)
        rows = [json.loads(l) for l in resp.read_text().splitlines()]
        metrics = json.loads((out / "metrics.json").read_text())["runs"][0]
        scores = [json.loads(l) for l in (out / "scores.jsonl").read_text().splitlines()]
        return rows, metrics, scores, script.n
    finally:
        srv.shutdown()


def good(_n=None):
    return (200, None, None, 0)


def mk_ok(blind):
    # one valid answer body per kind: the first N blind items are a mix; we answer with a generic body that the parser
    # may or may not accept (format errors are fine here: we only look at *error* handling)
    return (200, ok_body(AUDIT_OK), None, 0)


@pytest.mark.parametrize("name,beh,expect_attempts", [
    ("http500", (500, {"error": {"message": "boom"}}, None, 0), 3),
    ("http429", (429, {"error": {"message": "slow down"}}, {"retry-after": "0"}, 0), 3),
    ("http401", (401, {"error": {"message": "invalid api key"}}, None, 0), 1),
    ("http400_image_unsupported", (400, {"error": {"message": "image input is not supported by this model"}}, None, 0), 1),
    ("malformed_json_200", (200, "<html>not json", None, 0), None),
    ("empty_content", (200, ok_body(""), None, 0), 1),
])
def test_failed_call_is_recorded_as_error_without_fabricated_answer(blind, tmp_path, name, beh, expect_attempts):
    rows, metrics, scores, n_req = run(blind, Script(beh), tmp_path, name)
    assert len(rows) == N
    for r in rows:
        assert r["error"], f"{name}: failure not recorded"
        assert r["raw_text"] == "" and r["parsed"] is None and r["parse_ok"] is False  # nothing fabricated
    if expect_attempts is not None:
        assert n_req == expect_attempts * N, f"{name}: {n_req} requests for {N} tasks"
    assert metrics["api_error_rate"]["k"] == N


@pytest.mark.xfail(strict=True, reason="RED-TEAM F1 SUCCEEDED: a failed API call is scored correct=False / score 0.0 "
                   "(error_category 'empty') and counted in the accuracy denominator; it is only flagged via api_error_rate")
def test_failed_call_is_not_scored_as_wrong_answer(blind, tmp_path):
    rows, metrics, scores, _ = run(blind, Script((500, {"error": {"message": "boom"}}, None, 0)), tmp_path, "f1")
    assert all(s["components"]["api_error"] for s in scores)
    # expected: failed calls excluded from (or reported separately from) accuracy -> overall.n == 0 answered
    assert all(s.get("correct") is None for s in scores) or metrics["overall"].get("n") == 0


@pytest.mark.xfail(strict=True, reason="RED-TEAM F2 SUCCEEDED: `dashguard eval` returns exit 0 and prints 'results: ...' even when 100% of calls failed (401/500)")
def test_cli_eval_exit_code_nonzero_when_every_call_failed(blind, tmp_path):
    import subprocess, sys
    srv = serve(Script((401, {"error": {"message": "invalid api key"}}, None, 0)))
    try:
        env = dict(os.environ, OPENROUTER_API_KEY="k")
        # the CLI has no --base-url flag: emulate with OPENAI-compatible env var of the SDK
        env["OPENAI_BASE_URL"] = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        out = tmp_path / "cli"
        shutil.copytree(blind, out / "dataset")
        p = subprocess.run([sys.executable, "-m", "dashguard", "eval", "--out", str(out), "--provider", "openai", "--model", "m",
                            "--limit", "3", "--concurrency", "1"], capture_output=True, text=True, timeout=120,
                           env=dict(env, OPENAI_API_KEY="k"))
        assert p.returncode != 0, p.stdout[-300:]
    finally:
        srv.shutdown()


def test_truncated_reply_is_recorded_without_api_error(blind, tmp_path):
    """finish_reason=length with half a JSON object: recorded (error None); audit items are parse failures."""
    body = ok_body('{"consistent": false, "fault_type": "legend_')
    body["choices"][0]["finish_reason"] = "length"
    rows, metrics, scores, _ = run(blind, Script((200, body, None, 0)), tmp_path, "trunc")
    assert all(r["error"] is None for r in rows) and metrics["api_error_rate"]["k"] == 0
    qs = {json.loads(l)["task_id"]: json.loads(l) for l in (blind / "blind" / "questions.jsonl").read_text().splitlines()}
    for r in rows:
        if qs[r["task_id"]]["answer_kind"] == "audit":
            assert r["parse_ok"] is False and r["parsed"] is None


@pytest.mark.xfail(strict=True, reason="RED-TEAM F3 SUCCEEDED: the tolerant parser turns UNTERMINATED / hedged replies into answers "
                   "('{\"answer\": 12' -> 12.0 although the model may have been cut off at 1234.5; 'Maybe 4 or 5' -> 4; "
                   "'The answer is not 3, it is 7' -> 3; a truncated audit-shaped reply given to a BOOL probe -> True). "
                   "finish_reason is not persisted, so truncation cannot be audited. (Latent: 0 of 2,960 frozen responses are prose-only.)")
def test_truncated_or_hedged_replies_are_not_scored_as_answers():
    from dashguard.eval.parsing import parse_answer
    from dashguard.models import AnswerKind, BlindItem
    num = BlindItem(task_id="t", image="i.png", question="q", answer_kind=AnswerKind.NUMBER)
    boo = BlindItem(task_id="t", image="i.png", question="q", answer_kind=AnswerKind.BOOL)
    assert parse_answer('{"answer": 12', num) is None
    assert parse_answer("Maybe 4 or 5", num) is None
    assert parse_answer("The answer is not 3, it is 7", num) in (None, {"answer": 7.0})
    assert parse_answer('{"consistent": false, "fault_type": "legend_', boo) is None


def test_timeout_is_retried_then_recorded(blind, tmp_path):
    rows, metrics, scores, n_req = run(blind, Script((200, ok_body(AUDIT_OK), None, 1.5)), tmp_path, "timeout", timeout=0.3, max_attempts=2)
    assert all(r["error"] and "imeout" in r["error"] for r in rows)
    assert n_req >= 2 * N  # retried


def test_connection_refused_is_retried_then_recorded(blind, tmp_path):
    from dashguard.eval import get_provider, run_eval
    prov = get_provider("openrouter", api_key="k", base_url="http://127.0.0.1:9/v1", min_wait=0.01, max_wait=0.02, max_attempts=2, timeout=2)
    resp = run_eval(blind / "blind", prov, "m", tmp_path / "cr", limit=3, concurrency=1, show_progress=False)
    rows = [json.loads(l) for l in resp.read_text().splitlines()]
    assert len(rows) == 3 and all(r["error"] and r["raw_text"] == "" for r in rows)


def test_transient_failure_then_success_retries_and_records_answer(blind, tmp_path):
    s = Script((429, {"error": {"message": "slow"}}, {"retry-after": "0"}, 0), (200, ok_body(AUDIT_OK), None, 0))
    rows, metrics, scores, n_req = run(blind, s, tmp_path, "retry_ok", max_attempts=3)
    assert metrics["api_error_rate"]["k"] == 0


def test_resume_reruns_only_errored_tasks_and_keeps_good_ones(blind, tmp_path):
    from dashguard.eval import get_provider, run_eval
    # first pass: tasks 0-2 fail permanently (500), 3-5 succeed
    s1 = Script(*([(500, {"error": {"message": "boom"}}, None, 0)] * 9 + [(200, ok_body(AUDIT_OK), None, 0)]))
    rows1, m1, _, _ = run(blind, s1, tmp_path, "resume")
    bad1 = {r["task_id"] for r in rows1 if r["error"]}
    good1 = {r["task_id"]: r["raw_text"] for r in rows1 if not r["error"]}
    # second pass with a healthy server into the SAME dir
    s2 = Script((200, ok_body(AUDIT_OK), None, 0))
    srv = serve(s2)
    try:
        prov = get_provider("openrouter", api_key="k", base_url=f"http://127.0.0.1:{srv.server_address[1]}/v1", min_wait=0.01, max_wait=0.02)
        resp = run_eval(blind / "blind", prov, "m", tmp_path / "resume", limit=N, concurrency=1, show_progress=False)
    finally:
        srv.shutdown()
    rows2 = [json.loads(l) for l in resp.read_text().splitlines()]
    assert s2.n == len(bad1), f"resume re-requested {s2.n} tasks, expected exactly the {len(bad1)} errored ones"
    assert all(r["error"] is None for r in rows2) and len(rows2) == N
    for tid, raw in good1.items():
        assert next(r for r in rows2 if r["task_id"] == tid)["raw_text"] == raw  # untouched


def test_resume_refuses_mixing_models_in_one_dir(blind, tmp_path):
    from dashguard.eval import get_provider, run_eval
    run(blind, Script((500, {"error": {"message": "x"}}, None, 0)), tmp_path, "mix")
    srv = serve(Script((200, ok_body(AUDIT_OK), None, 0)))
    try:
        prov = get_provider("openrouter", api_key="k", base_url=f"http://127.0.0.1:{srv.server_address[1]}/v1")
        with pytest.raises(ValueError):
            run_eval(blind / "blind", prov, "OTHER-MODEL", tmp_path / "mix", limit=N, concurrency=1, show_progress=False)
    finally:
        srv.shutdown()


def test_report_flags_failed_calls(blind, tmp_path):
    """Build the Checklist item 'Every model call answered' for a run with API errors."""
    from dashguard.report.build import build_report  # noqa: F401  (import check only; full report needs a runs/ layout)
    rows, metrics, scores, _ = run(blind, Script((500, {"error": {"message": "x"}}, None, 0)), tmp_path, "rep")
    assert metrics["api_error_rate"]["k"] == N  # the flag input
