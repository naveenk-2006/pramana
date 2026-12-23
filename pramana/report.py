"""Turns a result into diagnosis.json, diagnosis.md, report.html and trace.jsonl."""
import base64
import json
from html import escape
from pathlib import Path

VERDICT = {"incident": "Real incident", "false_alarm": "False alarm", "undetermined": "Not enough evidence"}

ASSETS = Path(__file__).parent / "assets"


def _ids(x):
    return [x] if isinstance(x, str) else list(x or [])


def save(result, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    slim = {k: v for k, v in result.items() if k != "trace"}
    (out / "diagnosis.json").write_text(json.dumps(slim, indent=2, default=str, ensure_ascii=False), encoding="utf-8", newline="\n")
    (out / "diagnosis.md").write_text(markdown(result), encoding="utf-8", newline="\n")
    (out / "report.html").write_text(html(result), encoding="utf-8", newline="\n")
    with open(out / "trace.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(t, default=str, ensure_ascii=False) + "\n" for t in result["trace"])
    return out


def markdown(r):
    a = r["answer"]
    rc = a.get("root_cause") or {}
    lines = [f"# {r['incident']}: {VERDICT.get(a.get('verdict'), a.get('verdict'))}", "",
             f"- Signal: {r['signal'].get('message')}",
             f"- Confidence: **{r['confidence']}**",
             f"- Domain: {a.get('domain', '-')}",
             f"- Severity: {a.get('severity', '-')} ({a.get('severity_reason', '-')})", "", a.get("summary", ""), ""]
    if rc and a["verdict"] == "incident":
        lines += ["## Root cause", f"{rc.get('what')}", "", f"Component: `{rc.get('component')}`, time: {rc.get('when')} UTC", ""]
    if a.get("unproven_lead"):
        lines += ["## Lead, not proven", str(a["unproven_lead"].get("what")), ""]
    if a.get("causal_chain"):
        lines += ["## Causal chain"] + [f"{i}. {c.get('ts')} `{c.get('component')}` {c.get('event')} [{', '.join(_ids(c.get('evidence')))}]"
                                       for i, c in enumerate(a["causal_chain"], 1)] + [""]
    if a.get("claims"):
        lines += ["## Evidence for each claim"] + [f"- {c.get('text')} [{', '.join(_ids(c.get('evidence')))}: \"{c.get('quote')}\"]" for c in a["claims"]] + [""]
    lines += ["## Sealed predictions", "| | Suspect | Prediction | Expected | Got | Result |", "|---|---|---|---|---|---|"]
    lines += [f"| {p['id']} | {p['suspect']} | {p['statement']} | {p['expect']['op']} {p['expect']['value']} | {str(p['value'])[:60]} | "
              f"{p['result']}{' (not counted)' if p['peeked'] else ''} |".replace("\n", " ") for p in r["predictions"]]
    lines += ["", "## Why this confidence"] + [f"- [{'x' if c['ok'] else ' '}] {c['check']}: {c['detail']}" for c in r["checks"]]
    if a.get("ruled_out"):
        lines += ["", "## Ruled out"] + [f"- {x.get('suspect')}: {x.get('why')}" for x in a["ruled_out"] if isinstance(x, dict)]
    if a.get("missing_evidence"):
        lines += ["", "## Missing evidence"] + [f"- {x}" for x in a["missing_evidence"]]
    lines += ["", f"Status: {r['status']}. The agent has changed nothing."]
    return "\n".join(lines) + "\n"


def html(r):
    """One file that works offline: the same design as the web app, with style, font and data inside."""
    slim = {k: v for k, v in r.items() if k != "trace"}
    data = json.dumps(slim, default=str, ensure_ascii=False).replace("<", "\\u003c")       # logs must not be able to close the script tag
    font = base64.b64encode((ASSETS / "archivo.woff2").read_bytes()).decode()
    css, js = ((ASSETS / f).read_text(encoding="utf-8") for f in ("app.css", "report.js"))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(r['incident'])} diagnosis</title><style>@font-face{{font-family:"Archivo Variable";src:url(data:font/woff2;base64,{font}) format("woff2");font-weight:100 900}}</style>
<style>{css}</style></head><body><div id="page"></div><noscript>Turn on JavaScript, or open diagnosis.md.</noscript><script>{js}</script>
<script type="application/json" id="data">{data}</script>
<script>const r=JSON.parse(document.getElementById("data").textContent),p=document.getElementById("page");p.innerHTML=Pramana.render(r);Pramana.bind(p,r)</script></body></html>
"""
