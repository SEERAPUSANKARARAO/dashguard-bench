from __future__ import annotations

import base64
import json
import sys
import types
from types import SimpleNamespace as NS

import pytest

from dashguard.eval.baselines import FAULT_CLASSES
from dashguard.eval.parsing import parse_answer
from dashguard.eval.prompts import build_prompt
from dashguard.eval.providers import (
    UNSET_TEMPERATURE,
    ProviderConfigError,
    ProviderError,
    ProviderRequest,
    call_with_retries,
    get_provider,
    is_transient_error,
    load_answers_file,
)
from dashguard.eval.scoring import score_response
from dashguard.eval.textlayer import TextLayerItem
from dashguard.models import AnswerKind, BlindItem, to_blind_item

from .fixtures import fixture_tasks, response, task_by_id

PNG = b"\x89PNG\r\n\x1a\n" + b"fake-image-bytes"
B64 = base64.standard_b64encode(PNG).decode()


def req(kind=AnswerKind.NUMBER, image=PNG, condition="image") -> ProviderRequest:
    if condition == "text_layer":
        item = TextLayerItem(task_id="t1", image="", question="How many?", answer_kind=kind,
                             text_layer="PANEL: Sales\n  value: 5")
    else:
        item = BlindItem(task_id="t1", image="images/x.png", question="How many?", answer_kind=kind)
    return ProviderRequest(item=item, prompt=build_prompt(item, condition), condition=condition, image=image)


class HttpError(Exception):
    def __init__(self, status, msg="boom"):
        super().__init__(msg)
        self.status_code = status


def no_sleep(_):
    pass


# ------------------------------------------------------------------ fake clients
class FakeAnthropic:
    def __init__(self, text='{"answer": 5}', fail=None):
        self.calls, self.text, self.fail = [], text, list(fail or [])
        self.messages = NS(create=self._create)

    def _create(self, **kw):
        self.calls.append(kw)
        if self.fail:
            raise self.fail.pop(0)
        return NS(content=[NS(type="thinking", thinking=""), NS(type="text", text=self.text)],
                  usage=NS(input_tokens=11, output_tokens=7), stop_reason="end_turn")


def test_anthropic_payload_with_image():
    c = FakeAnthropic()
    p = get_provider("anthropic", client=c, sleep=no_sleep, effort="medium")
    res = p.complete(req(), "claude-test-model")
    kw = c.calls[0]
    assert kw["model"] == "claude-test-model" and kw["temperature"] == 0.0
    assert kw["max_tokens"] == p.max_tokens and kw["timeout"] == p.timeout
    assert kw["output_config"] == {"effort": "medium"}
    content = kw["messages"][0]["content"]
    assert content[0] == {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": B64}}
    assert content[1]["type"] == "text" and "How many?" in content[1]["text"]
    assert (res.text, res.input_tokens, res.output_tokens, res.temperature) == ('{"answer": 5}', 11, 7, 0.0)


@pytest.mark.parametrize("condition", ["question_only", "text_layer"])
def test_anthropic_payload_without_image_has_no_image_block(condition):
    c = FakeAnthropic()
    get_provider("anthropic", client=c, sleep=no_sleep).complete(req(image=None, condition=condition), "m")
    content = c.calls[0]["messages"][0]["content"]
    assert [b["type"] for b in content] == ["text"]
    assert B64 not in json.dumps(c.calls[0], default=str)


def test_temperature_dropped_once_when_the_api_rejects_it():
    c = FakeAnthropic(fail=[HttpError(400, "temperature is not supported for this model")])
    p = get_provider("anthropic", client=c, sleep=no_sleep)
    r1 = p.complete(req(), "m")
    r2 = p.complete(req(), "m")
    assert "temperature" in c.calls[0] and "temperature" not in c.calls[1] and "temperature" not in c.calls[2]
    assert r1.temperature == UNSET_TEMPERATURE and r2.temperature == UNSET_TEMPERATURE
    assert p.describe()["temperature_sent"] is False


def test_temperature_dropped_when_the_sdk_signature_has_no_such_argument():
    class Strict:
        def __init__(self):
            self.calls = []
            self.messages = NS(create=self.create)

        def create(self, *, model, max_tokens, messages, timeout):
            self.calls.append(model)
            return NS(content=[NS(type="text", text="ok")], usage=None, stop_reason="end_turn")

    c = Strict()
    res = get_provider("anthropic", client=c).complete(req(), "m")
    assert res.text == "ok" and res.temperature == UNSET_TEMPERATURE and c.calls == ["m"]


def test_temperature_none_never_sent():
    c = FakeAnthropic()
    get_provider("anthropic", client=c, temperature=None).complete(req(), "m")
    assert "temperature" not in c.calls[0]


def test_anthropic_empty_text_is_a_provider_error():
    c = FakeAnthropic(text="")
    with pytest.raises(ProviderError, match="empty response"):
        get_provider("anthropic", client=c, sleep=no_sleep).complete(req(), "m")


class FakeOpenAI:
    def __init__(self, text='{"answer": 5}'):
        self.calls = []
        self.text = text
        self.responses = NS(create=self._responses)
        self.chat = NS(completions=NS(create=self._chat))

    def _responses(self, **kw):
        self.calls.append(("responses", kw))
        return NS(output_text=self.text, usage=NS(input_tokens=21, output_tokens=9), status="completed")

    def _chat(self, **kw):
        self.calls.append(("chat", kw))
        msg = NS(content=self.text)
        return NS(choices=[NS(message=msg, finish_reason="stop")], usage=NS(prompt_tokens=31, completion_tokens=4))


def test_openai_responses_payload_image_and_text():
    c = FakeOpenAI()
    res = get_provider("openai", client=c, sleep=no_sleep).complete(req(), "any-model-id")
    api, kw = c.calls[0]
    assert api == "responses" and kw["model"] == "any-model-id" and kw["temperature"] == 0.0
    parts = kw["input"][0]["content"]
    assert parts[0] == {"type": "input_image", "image_url": f"data:image/png;base64,{B64}", "detail": "high"}
    assert parts[1]["type"] == "input_text" and "How many?" in parts[1]["text"]
    assert kw["max_output_tokens"] > 0 and kw["timeout"] > 0
    assert (res.input_tokens, res.output_tokens) == (21, 9)


def test_openai_chat_payload_image_url_data_uri():
    c = FakeOpenAI()
    res = get_provider("openai", client=c, api="chat", sleep=no_sleep).complete(req(), "m")
    api, kw = c.calls[0]
    assert api == "chat" and "max_completion_tokens" in kw
    parts = kw["messages"][0]["content"]
    assert parts[0]["type"] == "image_url" and parts[0]["image_url"]["url"] == f"data:image/png;base64,{B64}"
    assert (res.input_tokens, res.output_tokens) == (31, 4)


@pytest.mark.parametrize("api", ["responses", "chat"])
def test_openai_no_image_for_question_only(api):
    c = FakeOpenAI()
    get_provider("openai", client=c, api=api, sleep=no_sleep).complete(req(image=None, condition="question_only"), "m")
    assert B64 not in json.dumps(c.calls[0][1], default=str) and "image" not in json.dumps(c.calls[0][1]).replace(
        "No image is attached", "")


def test_openai_rejects_unknown_api_and_drops_temperature_for_reasoning_models():
    with pytest.raises(ValueError):
        get_provider("openai", client=FakeOpenAI(), api="legacy")

    class Reasoning(FakeOpenAI):
        def _responses(self, **kw):
            if "temperature" in kw:
                raise HttpError(400, "Unsupported parameter: 'temperature' is not supported with this model.")
            return super()._responses(**kw)

    c = Reasoning()
    res = get_provider("openai", client=c, sleep=no_sleep).complete(req(), "o-series")
    assert res.temperature == UNSET_TEMPERATURE and "temperature" not in c.calls[0][1]


class FakeGemini:
    def __init__(self, text='{"answer": 5}'):
        self.calls, self.text = [], text
        self.models = NS(generate_content=self._gen)

    def _gen(self, *, model, contents, config):
        self.calls.append(dict(model=model, contents=contents, config=config))
        usage = NS(prompt_token_count=40, candidates_token_count=6, thoughts_token_count=100)
        return NS(text=self.text, usage_metadata=usage, candidates=[NS(finish_reason="STOP")])


def test_gemini_payload_inline_image_bytes_and_config():
    c = FakeGemini()
    p = get_provider("gemini", client=c, sleep=no_sleep, timeout=30)
    res = p.complete(req(), "gemini-any")
    call = c.calls[0]
    parts = call["contents"][0]["parts"]
    assert parts[0] == {"inline_data": {"mime_type": "image/png", "data": PNG}}
    assert "How many?" in parts[1]["text"]
    assert call["model"] == "gemini-any"
    assert call["config"]["temperature"] == 0.0 and call["config"]["http_options"]["timeout"] == 30000
    assert call["config"]["max_output_tokens"] == p.max_tokens
    assert (res.input_tokens, res.output_tokens) == (40, 106)  # thinking tokens are billed output


def test_gemini_no_image_for_text_layer_and_empty_is_error():
    c = FakeGemini()
    get_provider("gemini", client=c, sleep=no_sleep).complete(req(image=None, condition="text_layer"), "m")
    assert [list(p) for p in c.calls[0]["contents"][0]["parts"]] == [["text"]]
    with pytest.raises(ProviderError, match="empty response"):
        get_provider("gemini", client=FakeGemini(text=None), sleep=no_sleep).complete(req(), "m")


# ------------------------------------------------------------------ retries
def test_retries_transient_errors_with_backoff_then_succeeds():
    sleeps = []
    c = FakeAnthropic(fail=[HttpError(429), HttpError(503)])
    p = get_provider("anthropic", client=c, sleep=sleeps.append, max_attempts=4)
    assert p.complete(req(), "m").text == '{"answer": 5}'
    assert len(c.calls) == 3 and len(sleeps) == 2


def test_non_transient_error_is_not_retried_and_attempts_are_bounded():
    c = FakeAnthropic(fail=[HttpError(401, "bad key")])
    with pytest.raises(HttpError):
        get_provider("anthropic", client=c, sleep=no_sleep).complete(req(), "m")
    assert len(c.calls) == 1
    c = FakeAnthropic(fail=[HttpError(500)] * 10)
    with pytest.raises(HttpError):
        get_provider("anthropic", client=c, sleep=no_sleep, max_attempts=3).complete(req(), "m")
    assert len(c.calls) == 3


def test_is_transient_error_classification():
    assert is_transient_error(HttpError(429)) and is_transient_error(HttpError(500))
    assert not is_transient_error(HttpError(400)) and not is_transient_error(ValueError("x"))
    assert is_transient_error(TimeoutError()) and is_transient_error(ConnectionError())

    class APITimeoutError(Exception):
        pass

    assert is_transient_error(APITimeoutError())
    assert call_with_retries(lambda: 7, sleep=no_sleep) == 7


# ------------------------------------------------------------------ config errors
@pytest.mark.parametrize("name,var", [("anthropic", "ANTHROPIC_API_KEY"), ("openai", "OPENAI_API_KEY"),
                                      ("gemini", "GEMINI_API_KEY")])
def test_missing_key_error_names_the_env_var(name, var, monkeypatch):
    for v in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY", "OPENAI_BASE_URL",
              "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(v, raising=False)
    with pytest.raises(ProviderConfigError, match=var):
        get_provider(name)


def test_missing_sdk_error_is_clear(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setitem(sys.modules, "anthropic", None)  # makes `import anthropic` raise ImportError
    with pytest.raises(ProviderConfigError, match="pip install anthropic"):
        get_provider("anthropic")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setitem(sys.modules, "google.genai", None)
    with pytest.raises(ProviderConfigError, match="pip install google-genai"):
        get_provider("gemini")


def test_sdk_client_constructed_lazily_with_key_and_no_sdk_retries(monkeypatch):
    seen = {}

    class FakeSDK:
        def __init__(self, **kw):
            seen.update(kw)
            self.messages = NS(create=lambda **k: NS(content=[NS(type="text", text="hi")], usage=None,
                                                     stop_reason="end_turn"))

    monkeypatch.setitem(sys.modules, "anthropic", types.SimpleNamespace(Anthropic=FakeSDK))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret-key")
    p = get_provider("anthropic", sleep=no_sleep)
    assert seen == {"api_key": "secret-key", "max_retries": 0}
    assert p.complete(req(), "m").text == "hi"
    assert "secret-key" not in json.dumps(p.describe())  # never recorded in run metadata


def test_gemini_key_fallback_and_sdk_client(monkeypatch):
    seen = {}
    genai = types.SimpleNamespace(Client=lambda **kw: seen.update(kw) or FakeGemini())
    monkeypatch.setitem(sys.modules, "google", types.SimpleNamespace(genai=genai, __path__=[]))
    monkeypatch.setitem(sys.modules, "google.genai", genai)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GOOGLE_API_KEY", "gk")
    p = get_provider("gemini", sleep=no_sleep)
    assert seen == {"api_key": "gk"} and p.complete(req(), "m").text


def test_unknown_provider_and_file_needs_path():
    with pytest.raises(ValueError, match="unknown provider"):
        get_provider("nonsense")
    with pytest.raises(ProviderConfigError):
        get_provider("file")


# ------------------------------------------------------------------ file provider
def write_answers(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return path


def test_file_provider_replays_and_last_line_wins(tmp_path):
    f = write_answers(tmp_path / "a.jsonl", [
        {"task_id": "t1", "raw_text": '{"answer": 1}'},
        {"task_id": "t1", "raw_text": '{"answer": 2}'},
        {"task_id": "t2", "response": '{"answer": 3}', "input_tokens": 5},
        {"task_id": "t3", "raw_text": {"answer": 4}},
    ])
    p = get_provider("file", path=f)
    assert not p.is_mock and p.name == "file"
    assert p.complete(req(), "m").text == '{"answer": 2}'
    item2 = BlindItem(task_id="t2", image="x", question="q", answer_kind=AnswerKind.NUMBER)
    r2 = p.complete(ProviderRequest(item=item2, prompt="p"), "m")
    assert r2.text == '{"answer": 3}' and r2.input_tokens == 5
    item3 = BlindItem(task_id="t3", image="x", question="q", answer_kind=AnswerKind.NUMBER)
    assert json.loads(p.complete(ProviderRequest(item=item3, prompt="p"), "m").text) == {"answer": 4}
    item9 = BlindItem(task_id="t9", image="x", question="q", answer_kind=AnswerKind.NUMBER)
    with pytest.raises(ProviderError, match="no imported answer"):
        p.complete(ProviderRequest(item=item9, prompt="p"), "m")


def test_file_provider_rejects_bad_files(tmp_path):
    with pytest.raises(ProviderConfigError, match="not found"):
        load_answers_file(tmp_path / "missing.jsonl")
    bad = tmp_path / "bad.jsonl"
    bad.write_text("not json\n")
    with pytest.raises(ProviderConfigError, match="invalid JSON"):
        load_answers_file(bad)
    bad.write_text('{"raw_text": "x"}\n')
    with pytest.raises(ProviderConfigError, match="task_id"):
        load_answers_file(bad)
    bad.write_text('{"task_id": "t"}\n')
    with pytest.raises(ProviderConfigError, match="raw_text"):
        load_answers_file(bad)


# ------------------------------------------------------------------ mock provider
def run_mock(provider, tasks, condition="image"):
    out = []
    for t in tasks:
        item = to_blind_item(t)
        r = ProviderRequest(item=item, prompt=build_prompt(item), condition=condition)
        out.append(provider.complete(r, "mock-model").text)
    return out


def test_mock_is_marked_mock_and_deterministic():
    tasks = fixture_tasks()
    p1 = get_provider("mock", truth=tasks, seed=7)
    p2 = get_provider("mock", truth=tasks, seed=7)
    assert p1.is_mock is True and p1.name == "mock" and p1.describe()["is_mock"] is True
    assert run_mock(p1, tasks) == run_mock(p2, tasks)
    assert run_mock(get_provider("mock", truth=tasks, seed=8), tasks) != run_mock(p1, tasks)


def test_mock_perfect_and_always_wrong_profiles_hit_the_extremes():
    tasks = fixture_tasks()
    for profile, expect in (("perfect", True), ("always_wrong", False)):
        p = get_provider("mock", truth=tasks, profile=profile, format_error_rate=0.0, seed=3)
        for t, raw in zip(tasks, run_mock(p, tasks)):
            s = score_response(t, response(t.task_id, raw, provider="mock", is_mock=True))
            assert s.components["answered"], raw
            if profile == "perfect":
                # a perfect mock may still blur the element: never the verdict
                assert s.correct and (t.family == "probe" or s.components["detection"] is True)
            else:
                assert not s.correct


def test_mock_profile_by_task_type_text_good_geometry_poor():
    tasks = fixture_tasks()
    p = get_provider("mock", truth=tasks, profile="text_strong")
    by = task_by_id()
    assert p.accuracy_for(by["g1-probe0-read_kpi"]) > 0.9
    assert p.accuracy_for(by["g2-probe0-bar_read_value"]) < 0.4
    assert p.accuracy_for(by["g1-base-audit"]) > p.accuracy_for(by["g5-base-audit"])  # text vs visual fault
    assert p.accuracy_for(by["g5-base-audit"], "question_only") < p.accuracy_for(by["g5-base-audit"])
    custom = get_provider("mock", truth=tasks, profile={"read_kpi": 0.1, "default": 0.9})
    assert custom.accuracy_for(by["g1-probe0-read_kpi"]) == pytest.approx(0.1)
    assert custom.accuracy_for(by["g1-probe1-table_lookup"]) == pytest.approx(0.9)
    with pytest.raises(ValueError):
        get_provider("mock", profile="nope")


def test_mock_format_errors_are_unparseable_and_truthless_mock_answers_in_format():
    tasks = fixture_tasks()
    bad = run_mock(get_provider("mock", truth=tasks, format_error_rate=1.0), tasks)
    assert all(parse_answer(raw, to_blind_item(t)) is None for t, raw in zip(tasks, bad))
    blind = run_mock(get_provider("mock", format_error_rate=0.0, seed=1), tasks)  # no truth given
    assert all(parse_answer(raw, to_blind_item(t)) is not None for t, raw in zip(tasks, blind))


def test_mock_reads_truth_from_tasks_jsonl(tmp_path):
    from dashguard.io import write_jsonl

    write_jsonl(tmp_path / "tasks.jsonl", fixture_tasks())
    p = get_provider("mock", truth=tmp_path / "tasks.jsonl", profile="perfect", format_error_rate=0.0)
    assert len(p.tasks) == len(fixture_tasks())


# ------------------------------------------------------------------ baselines
def test_baselines_via_get_provider_and_answers():
    tasks = fixture_tasks()
    ac = get_provider("baseline:always_consistent")
    assert ac.name == "baseline:always_consistent" and not ac.is_mock
    outs = {t.task_id: parse_answer(raw, to_blind_item(t)) for t, raw in zip(tasks, run_mock(ac, tasks))}
    assert all(o is not None for o in outs.values())
    assert all(o["consistent"] for tid, o in outs.items() if "audit" in tid)
    scores = [score_response(t, response(t.task_id, raw, provider=ac.name)) for t, raw in zip(tasks, run_mock(ac, tasks))]
    audit_scores = {s.task_id: s for s in scores if "audit" in s.task_id}
    assert all(s.correct == (by_truth_clean(t)) for t in tasks if t.family == "audit"
               for s in [audit_scores[t.task_id]])


def by_truth_clean(task) -> bool:
    return bool(task.answer.value["consistent"])


def test_majority_baseline_uses_most_common_fault_class_of_the_dataset():
    tasks = fixture_tasks()  # value_mismatch and label_geometry have 2 faulty audits each (restyled)
    p = get_provider("baseline:always_faulty_majority_class", tasks=tasks)
    assert p.majority_class == "value_mismatch"  # tie broken deterministically by enum order
    out = parse_answer(run_mock(p, tasks[:1])[0], to_blind_item(tasks[0]))
    assert out["consistent"] is False and out["fault_type"] == "value_mismatch" and out["faulty_widget"] is None
    assert get_provider("baseline:always_faulty_majority_class").majority_class == FAULT_CLASSES[0]
    assert get_provider("baseline:always_faulty_majority_class", majority_class="legend_swap").majority_class == "legend_swap"
    with pytest.raises(ValueError):
        get_provider("baseline:always_faulty_majority_class", majority_class="none")


def test_uniform_random_is_seeded_and_covers_all_kinds():
    tasks = fixture_tasks()
    a = run_mock(get_provider("baseline:uniform_random", seed=1), tasks)
    assert a == run_mock(get_provider("baseline:uniform_random", seed=1), tasks)
    assert a != run_mock(get_provider("baseline:uniform_random", seed=2), tasks)
    assert all(parse_answer(raw, to_blind_item(t)) is not None for t, raw in zip(tasks, a))
    with pytest.raises(ValueError):
        get_provider("baseline:nope")


def test_real_provider_classes_never_see_tasks():
    import inspect

    from dashguard.eval import providers

    for cls in (providers.AnthropicProvider, providers.OpenAIProvider, providers.GeminiProvider,
                providers.FileProvider):
        src = inspect.getsource(cls)
        assert "Task" not in src.replace("TaskScore", "")  # only the mock/baselines may touch truth


# ---------------------------------------------------------------- Groq / OpenRouter (OpenAI-compatible)
def test_groq_uses_chat_without_detail_field_and_its_own_name():
    c = FakeOpenAI()
    prov = get_provider("groq", client=c, sleep=no_sleep)
    res = prov.complete(req(), "some/vision-model")
    api, kw = c.calls[0]
    assert prov.name == "groq" and api == "chat" and kw["model"] == "some/vision-model"
    img = kw["messages"][0]["content"][0]["image_url"]
    assert img == {"url": f"data:image/png;base64,{B64}"}  # no OpenAI-only "detail"
    assert "max_completion_tokens" in kw and "max_tokens" not in kw
    assert prov.describe()["base_url"] == "https://api.groq.com/openai/v1"
    assert (res.input_tokens, res.output_tokens) == (31, 4)


def test_openrouter_uses_max_tokens_and_its_own_name():
    c = FakeOpenAI()
    prov = get_provider("openrouter", client=c, sleep=no_sleep)
    prov.complete(req(), "vendor/model")
    api, kw = c.calls[0]
    assert prov.name == "openrouter" and api == "chat"
    assert "max_tokens" in kw and "max_completion_tokens" not in kw
    assert prov.describe()["base_url"] == "https://openrouter.ai/api/v1"


@pytest.mark.parametrize("name,var", [("groq", "GROQ_API_KEY"), ("openrouter", "OPENROUTER_API_KEY")])
def test_hosted_compatible_providers_need_their_own_key(monkeypatch, name, var):
    monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "not-this-one")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:1/v1")
    with pytest.raises(ProviderConfigError, match=var):
        get_provider(name)


def test_question_only_sends_no_image_to_groq_and_openrouter():
    for name in ("groq", "openrouter"):
        c = FakeOpenAI()
        get_provider(name, client=c, sleep=no_sleep).complete(req(image=None, condition="question_only"), "m")
        assert B64 not in json.dumps(c.calls[0][1], default=str)


def test_openai_default_payload_is_unchanged_by_the_compatible_providers():
    c = FakeOpenAI()
    get_provider("openai", client=c, api="chat", sleep=no_sleep).complete(req(), "m")
    kw = c.calls[0][1]
    assert kw["messages"][0]["content"][0]["image_url"]["detail"] == "high"
    assert "max_completion_tokens" in kw and "max_tokens" not in kw


def test_api_key_never_appears_in_provider_description(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-SECRET-VALUE")
    prov = get_provider("groq", client=FakeOpenAI(), sleep=no_sleep)
    assert "SECRET" not in json.dumps(prov.describe(), default=str)


# --------------------------------------------------------------------------- #
# Rate-limit friendly retries (free tiers / low-credit accounts)
# --------------------------------------------------------------------------- #
class _Err(Exception):
    def __init__(self, msg, code=None):
        super().__init__(msg)
        self.status_code = code


def test_retry_after_hint_parses_provider_texts():
    from dashguard.eval.providers import retry_after_hint
    assert retry_after_hint(_Err("Please retry in 47.734031714s.", 429)) == 47.734031714
    assert retry_after_hint(_Err("Please try again in 7.4s. Need more tokens?", 429)) == 7.4
    assert retry_after_hint(_Err("try again in 250ms", 429)) == 0.25
    assert retry_after_hint(_Err("{'headers': {'Retry-After': '120'}}", 402)) == 120.0
    assert retry_after_hint(_Err("Retry-After: 9999", 429)) == 130.0   # capped
    assert retry_after_hint(_Err("boom", 500)) is None


def test_call_with_retries_waits_at_least_the_server_hint():
    from dashguard.eval.providers import call_with_retries
    sleeps, calls = [], {"n": 0}

    def fn():
        calls["n"] += 1
        if calls["n"] < 3:
            raise _Err("Rate limit. Please try again in 20s.", 429)
        return "ok"

    assert call_with_retries(fn, max_attempts=5, min_wait=0.01, max_wait=0.05, sleep=sleeps.append) == "ok"
    assert len(sleeps) == 2 and all(s >= 21.0 for s in sleeps)


def test_402_retried_only_when_it_is_the_inflight_budget():
    from dashguard.eval.providers import call_with_retries, is_transient_error
    inflight = _Err("{'reason': 'in_flight_budget_exhausted', 'headers': {'Retry-After': '2'}}", 402)
    broke = _Err("Insufficient credits. Add more using https://openrouter.ai/settings/credits", 402)
    assert is_transient_error(inflight) is True
    assert is_transient_error(broke) is False
    n = {"calls": 0}

    def fn():
        n["calls"] += 1
        raise broke

    try:
        call_with_retries(fn, max_attempts=5, sleep=lambda s: None)
    except _Err:
        pass
    assert n["calls"] == 1      # a real out-of-credits 402 fails fast, no retry storm
