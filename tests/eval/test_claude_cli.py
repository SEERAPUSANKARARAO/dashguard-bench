"""claude_cli provider: isolation + parsing, tested against a fake `claude` executable (no network)."""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from dashguard.eval.claude_cli import ClaudeCLIProvider
from dashguard.eval.providers import ProviderError, ProviderRequest, get_provider
from dashguard.models import AnswerKind, BlindItem

ITEM = BlindItem(task_id="t1", image="images/x.png", question="Q?", answer_kind=AnswerKind.BOOL)


def _fake_cli(tmp_path: Path, body: str) -> str:
    p = tmp_path / "fakeclaude"
    p.write_text("#!/usr/bin/env python3\n" + body)
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return str(p)


OK_BODY = r'''
import json, os, sys
args = sys.argv[1:]
log = {"cwd_files": sorted(os.listdir(".")), "args": args}
open(os.environ["FAKE_LOG"], "w").write(json.dumps(log))
print(json.dumps({"is_error": False, "result": '{"answer": true}', "total_cost_usd": 0.001, "num_turns": 2,
  "usage": {"input_tokens": 5, "cache_read_input_tokens": 10, "cache_creation_input_tokens": 0, "output_tokens": 7},
  "modelUsage": {"claude-haiku-5-5": {}, "claude-sonnet-5-5": {}}}))
'''


def test_image_call_is_isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_LOG", str(tmp_path / "log.json"))
    prov = ClaudeCLIProvider(claude_bin=_fake_cli(tmp_path, OK_BODY))
    res = prov.complete(ProviderRequest(item=ITEM, prompt="PROMPT", condition="image", image=b"\x89PNG"), "claude-sonnet-5-5")
    log = json.loads((tmp_path / "log.json").read_text())
    assert log["cwd_files"] == ["dashboard.png"]  # nothing else is visible to the model
    a = log["args"]
    assert a[a.index("--tools") + 1] == "Read"
    assert "--no-session-persistence" in a and "--strict-mcp-config" in a
    assert a[a.index("--setting-sources") + 1] == "local"
    assert res.text == '{"answer": true}' and res.input_tokens == 15 and res.output_tokens == 7
    assert res.meta["resolved_model"] == "claude-sonnet-5-5"


def test_text_only_call_has_no_image_and_no_tools(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_LOG", str(tmp_path / "log.json"))
    prov = ClaudeCLIProvider(claude_bin=_fake_cli(tmp_path, OK_BODY))
    prov.complete(ProviderRequest(item=ITEM, prompt="PROMPT", condition="text_layer", image=None), "claude-haiku-5-5")
    log = json.loads((tmp_path / "log.json").read_text())
    assert log["cwd_files"] == []
    a = log["args"]
    assert a[a.index("--tools") + 1] == ""
    assert "dashboard.png" not in " ".join(a)


def test_error_result_raises_provider_error(tmp_path):
    body = 'import json\nprint(json.dumps({"is_error": True, "result": "API Error: 400 bad model"}))\n'
    prov = ClaudeCLIProvider(claude_bin=_fake_cli(tmp_path, body))
    with pytest.raises(ProviderError):
        prov.complete(ProviderRequest(item=ITEM, prompt="P", image=None), "m")


def test_registered_and_missing_binary(monkeypatch):
    monkeypatch.delenv("CLAUDE_CODE_EXECPATH", raising=False)
    monkeypatch.delenv("DASHGUARD_CLAUDE_BIN", raising=False)
    monkeypatch.setenv("PATH", "/nonexistent")
    prov = get_provider("claude_cli")
    assert prov.name == "claude_cli" and prov.is_mock is False
    with pytest.raises(Exception):
        prov.prepare()
