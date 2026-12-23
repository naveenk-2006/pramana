"""Recommends what should change, after the diagnosis is finished. It never applies anything.

The model proposes small text edits. Code checks them on a private copy: does the text to replace exist
exactly once, does the file still parse, is the change small? The diff in the report is made by code.
The model may also replay the fix on the copied tables, with the same sealed predictions as in the investigation.
"""
import ast
import difflib
import json
from pathlib import Path

import sqlglot
import yaml

from pramana import playbooks
from pramana.evidence import mask
from pramana.llm import read_json

PROMPT = (Path(__file__).parent / "prompts/remedy.md").read_text(encoding="utf-8")
ACTIONS = ("code_change", "config_change", "infrastructure_change", "permission_change", "data_correction", "alert_rule_change",
           "wait", "escalate", "collect_evidence", "no_change")
WITH_FILES = ("code_change", "config_change", "alert_rule_change")
MAX_TURNS, MAX_REPAIRS, MAX_CHANGED = 8, 2, 40
LABEL = "PROPOSED_NOT_APPLIED"


def _parses(name, text):
    ext = Path(name).suffix.lower()
    try:
        if ext in (".yaml", ".yml"):
            yaml.safe_load(text)
        elif ext == ".json":
            json.loads(text)
        elif ext == ".py":
            ast.parse(text)
        elif ext == ".sql" and "{%" not in text:
            sqlglot.parse(text.replace("{{", "").replace("}}", ""), read="bigquery")
    except Exception as e:
        return f"{name} would no longer parse: {str(e)[:200]}"
    return None


def make_diff(tools, edits):
    """Returns (diff, checks, problems). Works on text in memory, the files stay as they are."""
    new, old, problems = {}, {}, []
    for e in edits:
        try:
            name, f = tools._find(str(e.get("path", "")))
        except ValueError as x:
            problems.append(str(x)[:200])
            continue
        if name not in old:
            old[name] = new[name] = f.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        find, replace = str(e.get("find") or ""), str(e.get("replace") or "")
        hits = new[name].count(find) if find else 0
        if hits != 1:
            problems.append(f"{name}: the text to replace was found {hits} times, it must be exactly once. Copy it exactly, without line numbers, with enough lines around it.")
            continue
        new[name] = new[name].replace(find, replace)
    problems += [p for n, t in new.items() if (p := _parses(n, t))]
    lines = [line for n in new for line in difflib.unified_diff(old[n].splitlines(), new[n].splitlines(), f"a/{n}", f"b/{n}", lineterm="")]
    changed = sum(line[:1] in "+-" and line[:3] not in ("+++", "---") for line in lines)
    if changed > MAX_CHANGED:
        problems.append(f"{changed} changed lines, the limit is {MAX_CHANGED}. Propose the smallest change that removes the cause.")
    if not lines and not problems:
        problems.append("the edits change nothing")
    checks = [f"{n}: text found exactly once, file still parses" for n in new] if not problems else []
    return mask("\n".join(lines)), checks, problems


def _check(p, tools):
    problems = []
    if p.get("action") not in ACTIONS:
        problems.append(f"action must be one of {', '.join(ACTIONS)}")
    for field in ("title", "why", "validation") + (("risks", "rollback") if p.get("action") not in ("no_change", "wait", "escalate") else ()):
        if not p.get(field):
            problems.append(f"{field} is missing")
    diff, checks = "", []
    edits = [e for e in p.get("edits") or [] if isinstance(e, dict)]
    if edits:
        diff, checks, more = make_diff(tools, edits)
        problems += more
    elif p.get("action") in WITH_FILES:
        problems.append("this action needs edits")
    elif p.get("action") not in ("no_change", "wait", "escalate") and not p.get("steps"):
        problems.append("without edits, list the exact steps for the engineer")
    return diff, checks, problems


def nothing_proven(answer):
    """Without a proven cause we do not suggest a change, only how to get the missing proof."""
    return {"status": LABEL, "action": "collect_evidence", "title": "Collect the missing evidence before changing anything",
            "why": "The cause is not proven, so any change would be a guess.", "steps": list(answer.get("missing_evidence") or []), "diff": "", "checks": [],
            "risks": [{"risk": "The problem continues while evidence is collected", "mitigation": "Ask the owner of the failing component to look at it in parallel"}],
            "validation": ["Run the investigation again when the missing evidence is available"], "rollback": ["Nothing was changed"], "what_if": []}


def recommend(inv, answer, level):
    """A short second loop with the same read-only tools."""
    if answer.get("verdict") == "undetermined":
        return nothing_proven(answer)
    keep = ("verdict", "summary", "root_cause", "causal_chain", "impact", "suspect", "unproven_lead")
    key = playbooks.for_domain(inv.books, answer.get("domain"))
    book = playbooks.show(inv.books, key, fixes=True)
    inv.opened.append(key)
    inv._log("playbook", name=key, title=f"{inv.books[key]['name']}, usual fixes")
    first = {"diagnosis": {k: answer[k] for k in keep if answer.get(k)}, "confidence": level, "blast_radius": {k: v for k, v in inv.impact.items() if k != "graph"},
             "files": [n for n, _ in inv.ws.files()][:200]}
    messages = [{"role": "user", "content": f"{json.dumps(first, indent=1, ensure_ascii=False, default=str)}\n\n{book}\n\nTables: {', '.join(t for t, _, _ in inv.ws.tables())}\n\nRecommend what should change."}]
    start, repairs = len(inv.ledger.entries), 0
    for turn in range(1, MAX_TURNS + 1):
        if inv.out_of_time():
            break
        reply = inv.llm.ask(PROMPT, messages)
        messages.append({"role": "assistant", "content": reply})
        try:
            actions = [a for a in read_json(reply)["actions"] if isinstance(a, dict)]
        except (ValueError, KeyError, TypeError) as e:
            messages.append({"role": "user", "content": f"Could not read that ({e}). Reply with one JSON object with \"actions\"."})
            continue
        final = next((a for a in actions if a.get("tool") == "propose"), None)
        if final:
            diff, checks, problems = _check(final, inv.tools)
            if problems and repairs < MAX_REPAIRS and turn < MAX_TURNS:
                repairs += 1
                inv._log("fix_sent_back", problems=problems)
                messages.append({"role": "user", "content": "The checker did not accept this:\n" + "\n".join(problems) + "\nCorrect it and propose again."})
                continue
            if any("find" in str(p) or "parse" in p or "limit" in p for p in problems):
                diff = ""                               # a broken patch is worse than none
            what_if = inv.ledger.entries[start:]
            p = json.loads(mask(json.dumps({k: final.get(k) for k in ("action", "title", "why", "target", "steps", "data_repair", "risks", "validation", "rollback", "alternatives")}, default=str)))
            inv._log("fix", action=p["action"], title=p["title"])
            return {"status": LABEL, **p, "diff": diff, "checks": checks, "open_problems": problems, "what_if": what_if}
        out = [inv._do({**a, "suspect": answer.get("suspect")} if a.get("tool") == "predict" else a) for a in actions[:3] if a.get("tool") not in ("conclude", "open_suspect")]
        left = MAX_TURNS - turn
        messages.append({"role": "user", "content": "\n\n".join(out) + f"\n\n({left} turns left)" + (" Propose now." if left <= 2 else "")})
    return {"status": LABEL, "action": "escalate", "title": "No fix could be prepared, ask the owner of the component", "why": "The step or time budget ended before a checked proposal was ready.",
            "steps": ["Review the root cause and its evidence with the owner of the component"], "diff": "", "checks": [], "risks": [], "validation": [], "rollback": [], "what_if": inv.ledger.entries[start:]}
