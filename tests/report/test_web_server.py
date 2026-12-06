"""DashGuard Console HTTP layer: read-only, safe paths, security headers, offline front end."""
import re
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from dashguard.report.data import truth_fault_type  # noqa: E402
from dashguard.web import server  # noqa: E402


@pytest.fixture()
def client(full_run):
    return TestClient(server.create_app(full_run.parent))


@pytest.fixture()
def run(full_run):
    return full_run.name


def _first_faulty(client, run):
    d = client.get(f"/api/runs/{run}/tasks", params={"limit": 100, "spoilers": "true"}).json()
    return next(it["id"] for it in d["items"] if it.get("fault") not in (None, "No fault", "Clean (no fault)"))


def test_pages_and_assets(client):
    r = client.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"] and "DashGuard Console" in r.text
    for path, kind in (("/static/app.js", "javascript"), ("/static/app.css", "css"), ("/static/viewer.js", "javascript")):
        got = client.get(path)
        assert got.status_code == 200 and kind in got.headers["content-type"]
    font = client.get("/fonts/DejaVuSans.ttf")
    assert font.status_code == 200 and len(font.content) > 100_000
    assert client.get("/fonts/evil.ttf").status_code == 404
    assert client.get("/static/../server.py").status_code in (400, 404)


def test_security_headers(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["read_only"] is True
    csp = r.headers["content-security-policy"]
    assert "default-src 'self'" in csp and "script-src 'self'" in csp and "frame-ancestors 'none'" in csp
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["referrer-policy"] == "no-referrer"
    assert "/home/" not in r.text  # health reports the folder name, never an absolute path


def test_every_route_is_read_only(client, run):
    for path in ("/api/runs", f"/api/runs/{run}/overview", f"/api/runs/{run}/tasks"):
        for method in ("post", "put", "delete", "patch"):
            assert getattr(client, method)(path).status_code == 405


def test_unknown_and_traversal_runs_are_404(client, run):
    for bad in ("nope", "..", "%2e%2e", "%2e%2e%2fetc", "a%2fb"):
        assert client.get(f"/api/runs/{bad}/overview").status_code == 404
    assert client.get(f"/media/{run}/..%2f..%2fetc%2fpasswd.png").status_code == 404
    assert client.get(f"/media/{run}/missing.png").status_code == 404
    assert client.get(f"/api/runs/{run}/tasks/missing").status_code == 404


def test_answer_key_is_only_sent_on_request(client, run):
    tid = _first_faulty(client, run)
    hidden = client.get(f"/api/runs/{run}/tasks/{tid}")
    assert hidden.status_code == 200 and "answer" not in hidden.json() and "boxes" not in hidden.json()
    shown = client.get(f"/api/runs/{run}/tasks/{tid}", params={"reveal": "true"}).json()
    assert shown["answer"] and shown["boxes"]
    lst = client.get(f"/api/runs/{run}/tasks", params={"limit": 100})
    assert lst.status_code == 200 and '"fault"' not in lst.text
    assert client.get(f"/api/runs/{run}/tasks", params={"fault": "value_mismatch"}).status_code == 400


def test_image_urls_never_contain_the_fault_name(client, run):
    d = client.get(f"/api/runs/{run}/tasks", params={"limit": 100}).json()
    for it in d["items"]:
        assert re.fullmatch(r"[A-Za-z0-9]+", it["id"])  # opaque id, safe in a URL
    tid = d["items"][0]["id"]
    png = client.get(f"/media/{run}/{tid}.png")
    assert png.status_code == 200 and png.headers["content-type"] == "image/png" and png.content[:4] == b"\x89PNG"
    jpg = client.get(f"/media/{run}/{tid}.jpg", params={"w": 320})
    assert jpg.status_code == 200 and jpg.headers["content-type"] == "image/jpeg" and len(jpg.content) < len(png.content)


def test_json_endpoints_work(client, run):
    assert client.get("/api/runs").json()[0]["id"] == run
    assert client.get(f"/api/runs/{run}/overview").json()["counts"]["tasks"] > 0
    assert client.get(f"/api/runs/{run}/models").json()["runs"]
    assert client.get(f"/api/runs/{run}/proof").json()["validation"]["n_total"] > 0
    assert client.get(f"/api/runs/{run}/models", params={"mock": "true"}).status_code == 200


def test_exports_download(client, run):
    csv_r = client.get(f"/api/runs/{run}/export/leaderboard")
    assert csv_r.status_code == 200 and csv_r.headers["content-type"].startswith("text/csv")
    assert "attachment" in csv_r.headers["content-disposition"]
    assert csv_r.text.splitlines()[0].startswith("model,")
    js = client.get(f"/api/runs/{run}/export/leaderboard", params={"fmt": "json"})
    assert js.status_code == 200 and isinstance(js.json(), list)
    assert client.get(f"/api/runs/{run}/export/tasks").text.splitlines()[0].find("fault_type") == -1
    assert client.get(f"/api/runs/{run}/export/nope").status_code == 400
    assert client.get(f"/api/runs/{run}/export/leaderboard", params={"fmt": "xml"}).status_code == 400


def test_empty_workspace_is_handled(tmp_path):
    c = TestClient(server.create_app(tmp_path / "does-not-exist"))
    assert c.get("/api/runs").json() == []
    assert c.get("/api/health").json()["runs"] == []
    assert c.get("/").status_code == 200


def test_front_end_is_self_contained_and_never_uses_innerhtml_on_data():
    """The judges run this offline: no CDN, no remote font, no external script. Data goes in with textContent."""
    static = Path(server.STATIC)
    files = list(static.glob("*"))
    assert {f.name for f in files} >= {"index.html", "app.css", "app.js", "ui.js", "charts.js", "viewer.js"}
    for f in files:
        text = f.read_text(encoding="utf-8")
        remote = [u for u in re.findall(r"https?://[^\s\"')]+", text) if "www.w3.org/2000/svg" not in u]
        assert not remote, f"{f.name} references an external URL: {remote}"
        assert "@import" not in text
    for name in ("app.js", "charts.js", "viewer.js"):
        assert "innerHTML" not in (static / name).read_text(encoding="utf-8"), f"{name} must not use innerHTML"
    assert "innerHTML" in (static / "ui.js").read_text(encoding="utf-8")  # only for the constant icon paths


def test_cli_serve_is_registered():
    from dashguard import cli

    with pytest.raises(SystemExit) as e:
        cli.main(["serve", "--help"])
    assert e.value.code == 0
