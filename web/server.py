"""The web app: pick or upload an incident, watch the agent work, review the diagnosis.

It only listens on this computer (127.0.0.1). The agent itself is the same one as on the command line.
"""
import io
import json
import re
import shutil
import threading
import time
import zipfile
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from pramana import impact
from pramana.agent import Investigation
from pramana.evidence import mask
from pramana.llm import LLM
from pramana.report import save
from sandbox import breaker
from web.live import Watch

ROOT = Path(__file__).resolve().parent.parent
DIST = Path(__file__).parent / "dist"                     # built with Vite from web/app
RUNS, UPLOADS, SAMPLES = ROOT / "runs", ROOT / "uploads", ROOT / "samples"
GROUPS = {"final": ROOT / "incidents_final", "practice": ROOT / "incidents", "unseen": ROOT / "incidents_new", "injection": ROOT / "incidents_injection", "uploaded": UPLOADS}
BROKEN, ANSWERS = ROOT / "broken", ROOT / "broken_answers"     # answers stay outside the folder the agent gets
GROUPS["broken"] = BROKEN
MAX_ZIP, MAX_UNPACKED, MAX_FILES, MAX_LIVE = 60_000_000, 300_000_000, 5000, 2

app = FastAPI(title="Pramana", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


@app.middleware("http")
async def protect(request: Request, call_next):
    # another website cannot send this header without permission, so it cannot start runs in your name
    if request.method != "GET" and request.headers.get("x-pramana") != "1":
        return HTMLResponse("missing X-Pramana header", status_code=403)
    r = await call_next(request)
    r.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Cache-Control"] = "no-cache"
    return r


# ---------- model ----------
def model_status():
    try:
        llm = LLM()
    except SystemExit:
        return {"ready": False, "model": None, "why": "No model is set. Copy .env.example to .env, fill in one model and restart."}
    if llm.backend == "claude" and not shutil.which("claude"):
        return {"ready": False, "model": llm.model, "why": "The claude command line tool was not found."}
    return {"ready": True, "model": llm.model, "backend": llm.backend}


# ---------- incidents ----------
def folders():
    """Every incident we may open. Requests are looked up here and never turned into paths."""
    return {f"{g}/{d.name}": d for g, base in GROUPS.items() if base.is_dir() for d in sorted(base.iterdir()) if d.is_dir()}


def read_signal(folder):
    for f in sorted([*folder.glob("signal*"), *folder.glob("alert*"), *folder.glob("ticket*")], key=lambda f: f.suffix != ".json"):
        if not f.is_file():
            continue
        text = mask(f.read_text(encoding="utf-8", errors="replace"))
        try:
            d = json.loads(text)
            alerts = d if isinstance(d, list) else d.get("alerts") if isinstance(d, dict) else None
            if alerts and isinstance(alerts[0], dict):
                d = {**alerts[0], "message": f"{len(alerts)} alerts. First: {alerts[0].get('message')}" if len(alerts) > 1 else alerts[0].get("message")}
            if isinstance(d, dict):
                return {k: str(d.get(k) or "")[:400] for k in ("message", "source", "component", "raised_at")}
        except ValueError:
            pass
        return {"message": text[:300]}
    return {"message": "No signal file. The agent will look for anything abnormal."}


@app.get("/api/status")
def status():
    return model_status()


@app.get("/api/incidents")
def incidents():
    return [{"key": k, "id": d.name, "group": k.split("/")[0], "signal": read_signal(d),
             "sample": (SAMPLES / d.name / "diagnosis.json").exists() and k.split("/")[0] not in ("uploaded", "broken")} for k, d in folders().items()]


@app.post("/api/incidents")
async def upload(request: Request, x_filename: str = Header("incident.zip")):
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_ZIP:
            raise HTTPException(413, "The zip is larger than 60 MB.")
    try:
        key = unpack(bytes(data), x_filename)
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError):
        raise HTTPException(400, "This is not a zip file we can open. Zip the incident folder and try again.")
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"key": key}


@app.get("/api/breaks")
def breaks():
    return breaker.menu()


class Break(BaseModel):
    what: str
    where: str = ""


@app.get("/api/live")
def live_platform():
    return watch.look()


@app.post("/api/breaks")
def break_it(body: Break):
    """Break the running platform. The monitor is not told, it has to notice."""
    try:
        watch.break_it(body.what, body.where)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(409, str(e))
    return {"ok": True}


class Auto(BaseModel):
    on: bool


@app.post("/api/live/auto")
def auto(body: Auto):
    watch.set_auto(body.on)
    return {"ok": True}


@app.post("/api/live/reset")
def reset():
    """A new and healthy platform. The broken one is not repaired, because nothing here repairs anything."""
    watch.reset()
    return {"ok": True}


def unpack(data, filename):
    name = re.sub(r"[^A-Za-z0-9_-]+", "-", Path(filename).stem).strip("-")[:40] or "incident"
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        items = [i for i in z.infolist() if not i.is_dir() and "__MACOSX" not in i.filename]
        if not items:
            raise ValueError("The zip is empty.")
        if len(items) > MAX_FILES or sum(i.file_size for i in items) > MAX_UNPACKED:
            raise ValueError("The zip is too large after unpacking.")
        parts = [i.filename.replace("\\", "/").split("/") for i in items]
        if any(p in ("..", "") or ":" in p for ps in parts for p in ps):
            raise ValueError("The zip has unsafe file paths.")
        strip = 1 if all(len(p) > 1 for p in parts) and len({p[0] for p in parts}) == 1 else 0      # zip of one folder
        target, n = UPLOADS / name, 2
        while target.exists():
            target, n = UPLOADS / f"{name}-{n}", n + 1
        target.mkdir(parents=True)
        left = MAX_UNPACKED
        try:
            for item, p in zip(items, parts):
                p = p[strip:]
                out = target.joinpath(*p)
                if not out.resolve().is_relative_to(target.resolve()):
                    raise ValueError("The zip has unsafe file paths.")
                with z.open(item) as f:
                    body = f.read(left + 1)
                left -= len(body)
                if left < 0:
                    raise ValueError("The zip is too large after unpacking.")
                lower = [x.lower() for x in p]
                if ".git" in lower:                      # git settings can start programs, so they are not taken over
                    inside = lower[lower.index(".git") + 1:]
                    if not inside:
                        continue
                    if inside[-1].startswith("config") or inside[0] == "hooks":
                        body = b"[core]\n\trepositoryformatversion = 0\n" if inside == ["config"] else b""
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(body)
        except Exception:
            shutil.rmtree(target, ignore_errors=True)
            raise
    return f"uploaded/{target.name}"


# ---------- live runs ----------
class Stopped(Exception):
    pass


class Live(Investigation):
    """The same investigation. It only passes on every step so that the page can show it."""

    def __init__(self, folder, llm, run, **more):
        self.live = run
        super().__init__(folder, llm, say=lambda text: None, **more)

    def _log(self, kind, **data):
        super()._log(kind, **data)
        self.live["events"].append(json.loads(json.dumps(self.trace[-1], default=str)))
        if self.live["stop"]:
            raise Stopped


live, lock = {}, threading.Lock()


class Start(BaseModel):
    incident: str
    signal: str = Field("", max_length=20000)          # the problem in your own words, or alert JSON from a webhook


@app.post("/api/runs")
def start(body: Start):
    return begin(body.incident, signal=body.signal.strip() or None)


def begin(key, parent=None, **more):
    folder = folders().get(key)
    if not folder:
        raise HTTPException(404, "This incident does not exist.")
    state = model_status()
    if not state["ready"]:
        raise HTTPException(409, state["why"])
    with lock:
        if sum(r["status"] == "running" for r in live.values()) >= MAX_LIVE:
            raise HTTPException(409, "Two investigations are already running. Wait for one to finish or stop it.")
        base = f"{folder.name}-{datetime.now():%Y%m%d-%H%M%S}"
        rid, n = base, 2
        while rid in live or (RUNS / rid).exists():
            rid, n = f"{base}-{n}", n + 1
        signal = {"message": mask(more["signal"])[:300], "source": "engineer"} if more.get("signal") else read_signal(folder)
        live[rid] = {"id": rid, "incident": folder.name, "key": key, "parent": parent, "question": more.get("question"), "signal": signal, "model": state["model"],
                     "status": "running", "error": None, "events": [], "stop": False, "t0": time.time(), "seconds": 0}
    threading.Thread(target=work, args=(rid, folder, more), daemon=True).start()
    return {"id": rid}


def work(rid, folder, more):
    run, inv = live[rid], None
    try:
        inv = Live(folder, LLM(), run, **more)
        run["graph"] = {"edges": sorted([a, b] for a, b in inv.ws.lineage)[:400], "signal": sorted(impact._start(inv.ws, inv.ws.signal.get("component")))}
        result = inv.run()
        save(result, RUNS / rid)
        (RUNS / rid / "origin.json").write_text(json.dumps({"incident": run["key"], "parent": run["parent"]}), encoding="utf-8")
        run["status"] = "done"
    except Stopped:
        run["status"] = "stopped"
    except (Exception, SystemExit) as e:                 # LLM raises SystemExit when the provider keeps failing
        run["status"], run["error"] = "failed", mask(str(e))[:400] or type(e).__name__
    finally:
        run["seconds"] = round(time.time() - run["t0"], 1)
        if inv and run["status"] != "done":
            try:
                inv.ws.close()
            except Exception:
                pass


@app.get("/api/runs/{rid}")
def progress(rid: str, after: int = 0):
    run = live.get(rid)
    if not run:
        raise HTTPException(404, "This run is not active. Finished runs are in the list of past runs.")
    status = run["status"]                               # read first, so that no late step is missed
    return {"id": rid, "incident": run["incident"], "signal": run["signal"], "model": run["model"], "status": status, "error": run["error"],
            "question": run["question"], "graph": run.get("graph"), "seconds": round(time.time() - run["t0"], 1) if status == "running" else run["seconds"], "events": run["events"][max(after, 0):]}


@app.post("/api/runs/{rid}/stop")
def stop(rid: str):
    if rid not in live:
        raise HTTPException(404, "This run is not active.")
    live[rid]["stop"] = True
    return {"ok": True}


watch = Watch(BROKEN, ANSWERS, lambda key: begin(key))


# ---------- finished reports ----------
def report_folder(kind, rid):
    base = {"sample": SAMPLES, "run": RUNS}.get(kind)
    names = {d.name: d for d in base.iterdir() if (d / "diagnosis.json").exists()} if base and base.is_dir() else {}
    if rid not in names:
        raise HTTPException(404, "This report does not exist.")
    return names[rid]


def read_json_file(f):
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


@app.get("/api/runs")
def runs():
    out = [{"id": r["id"], "incident": r["incident"], "status": r["status"], "message": r["signal"].get("message"), "when": r["t0"]}
           for r in list(live.values()) if r["status"] != "done"]
    for f in RUNS.glob("*/diagnosis.json"):
        try:
            d = read_json_file(f)
            out.append({"id": f.parent.name, "incident": d["incident"], "status": "done", "message": d["signal"].get("message"), "when": f.stat().st_mtime,
                        "verdict": d["answer"].get("verdict"), "confidence": d["confidence"], "review": read_json_file(f.parent / "review.json")})
        except (ValueError, KeyError):
            continue
    return sorted(out, key=lambda r: -r["when"])


@app.get("/api/reports/{kind}/{rid}")
def report(kind: str, rid: str):
    d = report_folder(kind, rid)
    trace = d / "trace.jsonl"
    group, _, name = (read_json_file(d / "origin.json") or {}).get("incident", "").partition("/")
    broke = read_json_file(ANSWERS / f"{name}.json") if group == "broken" else None      # shown only next to a finished answer
    return {"broke": broke, "result": read_json_file(d / "diagnosis.json"), "review": read_json_file(d / "review.json"), "origin": read_json_file(d / "origin.json"),
            "trace": [json.loads(x) for x in trace.read_text(encoding="utf-8").splitlines() if x] if trace.exists() else []}


FILES = {"report": ("report.html", "text/html"), "package": ("approval_package.json", "application/json"),
         "trace": ("trace.jsonl", "application/x-ndjson"), "markdown": ("diagnosis.md", "text/markdown")}


@app.get("/api/reports/{kind}/{rid}/download")
def download(kind: str, rid: str, file: str = "report"):
    if file not in FILES:
        raise HTTPException(404, "This file does not exist.")
    name, media = FILES[file]
    path = report_folder(kind, rid) / name
    if not path.exists():
        raise HTTPException(404, "This run has no such file.")
    return FileResponse(path, filename=f"{rid}-{name}", media_type=media)


class Review(BaseModel):
    decision: str
    note: str = ""


DECISIONS = ("approve", "reject", "request_investigation")


@app.post("/api/reports/run/{rid}/review")
def review(rid: str, body: Review):
    """Stores the decision. Nothing is ever applied, an approval is only a record for the team."""
    folder = report_folder("run", rid)
    if body.decision not in DECISIONS:
        raise HTTPException(400, "Unknown decision.")
    if body.decision != "approve" and not body.note.strip():
        raise HTTPException(400, "Write a note first: what is wrong, or what should be checked?")
    note = body.note.strip()[:2000]
    d = {"decision": body.decision, "note": note, "at": f"{datetime.now():%Y-%m-%d %H:%M}", "applied_by_agent": False}
    if body.decision == "request_investigation":            # a new run starts with the question of the engineer
        origin = read_json_file(folder / "origin.json") or {}
        if origin.get("incident") not in folders():
            raise HTTPException(409, "The incident folder of this run is gone, so it cannot be investigated again.")
        old = read_json_file(folder / "diagnosis.json")["answer"]
        d["next_run"] = begin(origin["incident"], parent=rid, question=note, earlier=json.dumps(
            {k: old.get(k) for k in ("verdict", "summary", "root_cause", "unproven_lead", "missing_evidence")}, ensure_ascii=False))["id"]
    (folder / "review.json").write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    package = read_json_file(folder / "approval_package.json")
    if package:
        package["approval"].update(decision=body.decision, note=note, decided_at=d["at"], next_run=d.get("next_run"))
        (folder / "approval_package.json").write_text(json.dumps(package, indent=2, ensure_ascii=False), encoding="utf-8")
    return d


@app.get("/api/evaluation")
def evaluation():
    """The final test, counted from the raw result files."""
    rows = [read_json_file(f) | {"tag": f.parts[-3]} for f in sorted((ROOT / "eval/results").glob("*/*/final-*.json"))]
    models = []
    for tag in sorted({r["tag"] for r in rows}, reverse=True):
        mine = [r for r in rows if r["tag"] == tag]
        name = next((r["model"] for r in mine if r.get("model")), tag)
        models.append({"model": name, "methods": [
            {"method": m, "runs": len(g), "right": sum(r["right"] for r in g), "wrong_high": sum(not r["right"] and r["confidence"] == "HIGH" for r in g)}
            for m in ("full", "no_predictions", "one_prompt") if (g := [r for r in mine if r["method"] == m])]})
    first = [r for r in rows if r["method"] == "full"]
    return {"models": models, "cases": [{"incident": i, "fault": next(r["fault"] for r in first if r["incident"] == i), "runs": [r["right"] for r in first if r["incident"] == i]}
                                         for i in sorted({r["incident"] for r in first})]}


# ---------- pages ----------
@app.get("/")
def home():
    return FileResponse(DIST / "index.html")


app.mount("/ui", StaticFiles(directory=DIST), name="ui")
