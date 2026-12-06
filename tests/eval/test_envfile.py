import os

from dashguard.envfile import load_dotenv


def test_loads_keys_without_overriding_existing(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text(
        "# comment\n\nGROQ_API_KEY=abc123\nexport GEMINI_API_KEY='quoted value'\n"
        'OPENROUTER_API_KEY="dq"\nEMPTY=\nKEEP=from_file # note\nnot a line\n',
        encoding="utf-8")
    for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY", "EMPTY", "KEEP"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("KEEP", "from_shell")
    names = load_dotenv(f)
    assert sorted(names) == ["GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY"]
    assert os.environ["GROQ_API_KEY"] == "abc123"
    assert os.environ["GEMINI_API_KEY"] == "quoted value"
    assert os.environ["OPENROUTER_API_KEY"] == "dq"
    assert os.environ["KEEP"] == "from_shell"      # shell wins
    assert "EMPTY" not in os.environ               # empty values are skipped


def test_missing_file_is_not_an_error(tmp_path):
    assert load_dotenv(tmp_path / "nope.env") == []


def test_return_value_never_contains_secret(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text("GROQ_API_KEY=supersecret\n", encoding="utf-8")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert "supersecret" not in repr(load_dotenv(f))
