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
    monkeypatch.setattr(server, "BROKEN", tmp_path / "broken")
    monkeypatch.setattr(server, "ANSWERS", tmp_path / "answers")
    monkeypatch.setitem(server.GROUPS, "broken", tmp_path / "broken")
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
    assert client.post(url, json={"decision": "reject"}, headers=OK).status_code == 400
    assert client.post(url, json={"decision": "reject", "note": "no proof"}, headers=OK).status_code == 200
    package = client.get(f"/api/reports/run/{rid}/download?file=package").json()
    assert package["approval"]["decision"] == "reject" and package["approval"]["applied_by_agent"] is False
    assert client.get("/api/runs").json()[0]["review"]["note"] == "no proof"
    assert "I just know it" in client.get(f"/api/reports/run/{rid}/download").text


def test_more_investigation_starts_a_new_run_with_the_question(client, monkeypatch):
    asked = []

    class Curious(FakeModel):
        def ask(self, system, messages):
            asked.append(messages[0]["content"])
            return super().ask(system, messages)
    monkeypatch.setattr(server, "LLM", Curious)
    key = upload(client, {"signal.json": SIGNAL, "data/orders.csv": "id\n1\n"}).json()["key"]
    rid = client.post("/api/runs", json={"incident": key, "signal": "my own words"}, headers=OK).json()["id"]
    wait(client, rid)
    assert "my own words" in asked[0]
    d = client.post(f"/api/reports/run/{rid}/review", json={"decision": "request_investigation", "note": "check the loader"}, headers=OK).json()
    assert wait(client, d["next_run"])["status"] == "done"
    assert "check the loader" in asked[-1]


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


@pytest.fixture
def watch(client, monkeypatch):
    from web import live
    monkeypatch.setattr(live, "TICK", 0.1)
    calls = []

    def begin(key):
        calls.append(key)
        return {"id": "run-1"}
    w = live.Watch(server.BROKEN, server.ANSWERS, begin)
    w.calls = calls
    monkeypatch.setattr(server, "watch", w)
    return w


def wait_live(client, state):
    for _ in range(300):
        now = client.get("/api/live").json()
        if now["state"] == state:
            return now
        time.sleep(0.1)
    raise AssertionError(f"still {now}")


def test_monitor_notices_a_break_and_calls_the_agent(client, watch):
    assert all(b["where"] for b in client.get("/api/breaks").json())
    assert client.post("/api/breaks", json={"what": "ids", "where": "maa"}, headers=OK).status_code == 409      # not running yet
    wait_live(client, "running")
    assert client.post("/api/breaks", json={"what": "ids", "where": "nowhere"}, headers=OK).status_code == 400
    assert client.post("/api/breaks", json={"what": "ids", "where": "maa"}, headers=OK).json() == {"ok": True}
    alarm = wait_live(client, "alarm")["alarm"]
    assert alarm["alerts"] and alarm["run"] == "run-1" and watch.calls == ["broken/case-1"]
    truth = json.loads((server.ANSWERS / "case-1.json").read_text(encoding="utf-8"))
    assert truth["where"] == "Chennai"
    for f in (server.BROKEN / "case-1").rglob("*"):
        assert not f.is_file() or truth["text"].encode() not in f.read_bytes()
    assert truth["text"] not in json.dumps(alarm)
    client.post("/api/live/reset", headers=OK)
    assert client.get("/api/live").json()["alarm"] is None


def test_auto_mode_breaks_something_without_telling(client, watch):
    client.post("/api/live/auto", json={"on": True}, headers=OK)
    wait_live(client, "running")
    assert client.post("/api/breaks", json={"what": "ids", "where": "maa"}, headers=OK).status_code == 409
    now = wait_live(client, "alarm")
    assert now["checked"] >= 3 and now["auto"] and not now["broken"] and watch.calls == ["broken/case-1"]
    client.post("/api/live/reset", headers=OK)
    assert not client.get("/api/live").json()["auto"]


def test_every_break_choice_fits_the_platform():
    from sandbox import breaker
    text = (breaker.TEMPLATE / "config/jobs.yaml").read_text(encoding="utf-8")
    for table, (old, _, _) in breaker.CODE.items():
        assert old in (breaker.TEMPLATE / f"sql/{table}.sql").read_text(encoding="utf-8")
    assert all(f"{w[0]}:\n" in text for w in breaker.BREAKS["limit"][4])
