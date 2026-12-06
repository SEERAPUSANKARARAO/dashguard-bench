from __future__ import annotations

import json
import re

import pytest

from dashguard.eval.prompts import (
    CONDITIONS,
    FAULT_TYPE_VALUES,
    PROMPT_VERSION,
    build_prompt,
    prompt_sha256,
    template_fingerprint,
)
from dashguard.eval.textlayer import TextLayerItem
from dashguard.models import AnswerKind, BlindItem, FaultType, to_blind_item

from .fixtures import fixture_tasks


def item(kind, options=None, question="What is shown?") -> BlindItem:
    return BlindItem(task_id="t", image="images/x.png", question=question, answer_kind=kind, options=options)


def test_version_and_conditions():
    assert PROMPT_VERSION == "v1"
    assert CONDITIONS == ("image", "question_only", "text_layer")


def test_audit_prompt_has_fixed_json_block_and_all_fault_values():
    p = build_prompt(item(AnswerKind.AUDIT, question="AUDIT Q"))
    assert p.startswith("QUESTION\nAUDIT Q")
    for key in ("consistent", "fault_type", "faulty_widget", "faulty_element", "explanation"):
        assert f'"{key}"' in p
    for v in FAULT_TYPE_VALUES:
        assert v in p
    assert FAULT_TYPE_VALUES == tuple(f.value for f in FaultType) and "none" in FAULT_TYPE_VALUES
    assert "exactly one JSON object" in p


@pytest.mark.parametrize("kind,needle", [
    (AnswerKind.NUMBER, "<number>"), (AnswerKind.COUNT, "<integer>"),
    (AnswerKind.BOOL, "<true|false>"), (AnswerKind.TEXT, "<short answer text>"),
])
def test_probe_prompts_spell_out_type(kind, needle):
    p = build_prompt(item(kind))
    assert '{"answer":' in p and needle in p
    assert "fault_type" not in p


def test_choice_prompt_lists_options():
    p = build_prompt(item(AnswerKind.CHOICE, ["Line A", "Line B"]))
    assert "- Line A" in p and "- Line B" in p and "exactly one of these options" in p


def test_choice_without_options_is_an_error():
    with pytest.raises(ValueError):
        build_prompt(item(AnswerKind.CHOICE, None))


def test_condition_preambles():
    q = item(AnswerKind.NUMBER)
    img = build_prompt(q, "image")
    qo = build_prompt(q, "question_only")
    assert "No image is attached" in qo and "No image is attached" not in img
    assert img.startswith("QUESTION")


def test_text_layer_prompt_embeds_layer_and_requires_it():
    tl = TextLayerItem(task_id="t", image="", question="Q?", answer_kind=AnswerKind.NUMBER,
                       text_layer="PANEL: A\n  value: 5")
    p = build_prompt(tl, "text_layer")
    assert "TEXT LAYER" in p and "PANEL: A\n  value: 5" in p
    assert p.index("PANEL: A") < p.index("QUESTION")
    with pytest.raises(ValueError):
        build_prompt(item(AnswerKind.NUMBER), "text_layer")  # plain BlindItem has no layer


def test_unknown_condition_and_non_blind_input_rejected():
    with pytest.raises(ValueError):
        build_prompt(item(AnswerKind.NUMBER), "audio")
    task = fixture_tasks()[0]
    with pytest.raises(TypeError):
        build_prompt(task)  # a Task must never reach a prompt


def test_prompt_is_deterministic_and_sha_is_stable_hex():
    it = item(AnswerKind.BOOL)
    assert build_prompt(it) == build_prompt(it)
    sha = prompt_sha256(build_prompt(it))
    assert re.fullmatch(r"[0-9a-f]{64}", sha) and sha == prompt_sha256(build_prompt(it))
    assert sha != prompt_sha256(build_prompt(it, "question_only"))
    assert re.fullmatch(r"[0-9a-f]{64}", template_fingerprint())


def test_prompts_for_all_fixture_tasks_leak_no_hidden_fields():
    for t in fixture_tasks():
        p = build_prompt(to_blind_item(t))
        assert "FAULT-DETAIL-XYZ" not in p and "w-hidden-id" not in p
        assert t.task_id not in p  # ids carry the variant (clean_twin / restyled)
        assert t.image_path not in p and t.spec_id not in p
        if t.family == "audit" and t.fault is not None:
            truth = t.answer.value
            for field in ("faulty_widget", "faulty_element"):
                if truth.get(field):
                    assert truth[field] not in p
        json.dumps(p)  # plain text
