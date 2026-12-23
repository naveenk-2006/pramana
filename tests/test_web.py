import io
import json
import time
import zipfile

import pytest
from fastapi.testclient import TestClient

from web import server

OK = {"X-Pramana": "1"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "UPLOADS", tmp_path / "uploads")
    monkeypatch.setattr(server, "RUNS", tmp_path / "runs")
    monkeypatch.setitem(server.GROUPS, "uploaded", tmp_path / "uploads")
    monkeypatch.setattr(server, "live", {})
    return TestClient(server.app)


def make_zip(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return b.getvalue()


SIGNAL = json.dumps({"message": "orders are missing", "raised_at": "2026-12-01 10:00:00"})


def upload(client, files):
    return client.post("/api/incidents", content=make_zip(files), headers=OK)


def test_upload_is_listed_without_its_outer_folder(client):
    key = upload(client, {"mine/signal.json": SIGNAL, "mine/data/orders.csv": "id\n1\n"}).json()["key"]
    found = next(i for i in client.get("/api/incidents").json() if i["key"] == key)
    assert found["signal"]["message"] == "orders are missing"
    assert (server.UPLOADS / "incident" / "data" / "orders.csv").exists()


@pytest.mark.parametrize("bad", ["../evil.txt", "a/../../evil.txt", "C:/evil.txt", "/evil.txt"])
def test_zip_cannot_write_outside(client, bad):
    assert upload(client, {"signal.json": SIGNAL, bad: "x"}).status_code == 400
    assert not list(server.UPLOADS.parent.rglob("evil.txt"))


def test_bad_zip_is_refused(client):
    assert client.post("/api/incidents", content=b"not a zip", headers=OK).status_code == 400


def test_uploaded_git_settings_are_dropped(client):
    upload(client, {"signal.json": SIGNAL, "r/.git/config": "[gpg]\nprogram = evil", "r/.git/hooks/post-checkout": "evil", "r/.git/HEAD": "ref: refs/heads/main"})
    git = server.UPLOADS / "incident" / "r" / ".git"
    assert "evil" not in (git / "config").read_text() and "evil" not in (git / "hooks/post-checkout").read_text()


def test_other_websites_cannot_start_anything(client):
    assert client.post("/api/runs", json={"incident": "practice/inc-03"}).status_code == 403
    assert client.get("/api/incidents", headers={"Host": "evil.example"}).status_code == 400


def test_unknown_incident_and_report(client):
    assert client.post("/api/runs", json={"incident": "../../secret"}, headers=OK).status_code == 404
    assert client.get("/api/reports/run/..%2F..").status_code == 404


class FakeModel:
    """Concludes at once without proof, so the checker has to refuse the answer."""
    backend, model, version, temperature = "openai", "fake", "fake", 0
    usage = {"calls": 0, "input_tokens": 0, "output_tokens": 0}

    def ask(self, system, messages):
        return json.dumps({"thought": "done", "actions": [{"tool": "conclude", "harm": "yes", "verdict": "incident", "suspect": "S1", "summary": "I just know it",
                                                           "root_cause": {"component": "orders", "what": "a guess", "origin": "change"}, "claims": [], "causal_chain": []}]})


def wait(client, rid):
    for _ in range(200):
        d = client.get(f"/api/runs/{rid}").json()
        if d["status"] != "running":
            return d
        time.sleep(0.05)
    raise AssertionError("the run did not end")


def test_run_from_start_to_review(client, monkeypatch):
    monkeypatch.setattr(server, "LLM", FakeModel)
    key = upload(client, {"signal.json": SIGNAL, "data/orders.csv": "id\n1\n"}).json()["key"]
    rid = client.post("/api/runs", json={"incident": key}, headers=OK).json()["id"]
    d = wait(client, rid)
    assert d["status"] == "done" and d["events"], d["error"]
    r = client.get(f"/api/reports/run/{rid}").json()
    assert r["result"]["confidence"] == "INSUFFICIENT" and r["result"]["answer"]["verdict"] == "undetermined"
    url = f"/api/reports/run/{rid}/review"
    assert client.post(url, json={"decision": "sent_back"}, headers=OK).status_code == 400
    assert client.post(url, json={"decision": "sent_back", "note": "no proof"}, headers=OK).status_code == 200
    assert client.get("/api/runs").json()[0]["review"]["note"] == "no proof"
    assert "I just know it" in client.get(f"/api/reports/run/{rid}/download").text


def test_model_failure_is_shown(client, monkeypatch):
    class Broken(FakeModel):
        def ask(self, *a):
            raise SystemExit("Model call failed: 401")
    monkeypatch.setattr(server, "LLM", Broken)
    rid = client.post("/api/runs", json={"incident": "practice/inc-03"}, headers=OK).json()["id"]
    d = wait(client, rid)
    assert d["status"] == "failed" and "401" in d["error"]


def test_report_data_cannot_close_the_script():
    from pramana.report import html
    r = json.loads((server.SAMPLES / "inc-03/diagnosis.json").read_text(encoding="utf-8"))
    r["answer"]["summary"] = "</script><img src=x onerror=alert(1)>"
    assert "<img src=x" not in html(r)
