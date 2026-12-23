"""The investigation loop.

One agent, no fixed stages. The model decides what to look at. This file only keeps the
books: evidence ids, sealed predictions, the step budget and the final checks.
"""
import json
import os
import time
from datetime import timedelta
from pathlib import Path

import psutil

from pramana import detect, impact, playbooks, remedy, verifier
from pramana.evidence import EvidenceStore, mask
from pramana.llm import read_json
from pramana.predictions import Ledger
from pramana.tools import Tools
from pramana.workspace import Workspace

PROMPT = (Path(__file__).parent / "prompts/investigator.md").read_text(encoding="utf-8")
MAX_TURNS = 24
MAX_REPAIRS = 3
MAX_MINUTES = float(os.getenv("PRAMANA_MAX_MINUTES", "15"))


class Investigation:
    def __init__(self, folder, llm, say=print, use_predictions=True, signal=None, question=None, earlier=None):
        """signal: replaces the signal file (webhook, free text). question: what an engineer wants to know after sending it back."""
        self.t0, self.cpu0 = time.time(), time.process_time()
        self.ws = Workspace(folder, signal)
        self.books = playbooks.load()
        self.question, self.earlier = question, earlier
        self.llm, self.say = llm, say
        self.use_predictions = use_predictions          # switched off only for the ablation in eval/
        self.evidence = EvidenceStore()
        self.ledger = Ledger(self.ws, self.evidence)
        self.tools = Tools(self.ws, self.evidence, self.ledger)
        self.trace, self.calls = [], 0
        self.opened, self.flags, self.impact = [], [], {}

    def _log(self, kind, **data):
        self.trace.append({"t": round(time.time() - self.t0, 1), "kind": kind, **data})

    def out_of_time(self, share=1.0):
        return time.time() - self.t0 > MAX_MINUTES * 60 * share

    def _flag(self, eid, text):
        """Text that talks to the agent is shown to the engineer. It is still only data."""
        found = detect.suspicious(text)
        if found and not any(f["text"] == found for f in self.flags):
            self.flags.append({"evidence": eid, "text": found})
            self._log("suspicious", evidence=eid, text=found)
            self.say(f"    suspicious text in {eid}, treated as data: {found[:100]}")

    # ---------- first message ----------
    def _overview(self):
        sid, signal = self.evidence.add("signal", "the signal", json.dumps(self.ws.alerts if len(self.ws.alerts) > 1 else self.ws.signal, indent=1, ensure_ascii=False, default=str))
        self._flag(sid, signal)
        tables = "\n".join(f"{t} ({n} rows): " + ", ".join(f"{c} {k}" for c, k in cols) for t, n, cols in self.ws.tables())
        files = "\n".join(n for n, _ in self.ws.files())
        notes = "\n".join(self.ws.notes)
        iid, inventory = self.evidence.add("inventory", "what is available",
                                           f"TABLES\n{tables}\n\nFILES\n{files}" + (f"\n\nPROBLEMS\n{notes}" if notes else ""))
        have, lack = self.ws.sources()
        cid, unusual = self.evidence.add("scan", "first scan: simple statistics over all tables, logs and metrics", "\n".join(detect.scan(self.ws)))
        self._flag(cid, unusual)
        self._log("scan", evidence=cid, text=unusual, available=have, unavailable=lack, alerts=len(self.ws.alerts))
        extra = ""
        if len(self.ws.alerts) > 1:
            same = detect.repeats(self.ws.alerts)
            extra += f"\n\n{len(self.ws.alerts)} ALERTS. Put every one into a group." + (" Repeats found by code: " + ", ".join(f"{a} repeats {b}" for a, b in same.items()) if same else "")
        if self.question:
            extra += f"\n\nAN ENGINEER SENT THE EARLIER DIAGNOSIS BACK AND ASKS:\n{mask(self.question)}\nEarlier conclusion, not proven and possibly wrong:\n{mask(self.earlier or '-')}\nAnswer the question with new evidence."
        raised = verifier.parse_time(signal)
        day = ""
        if raised:                                      # models are bad at weekdays, so give them the dates
            same = ", ".join(f"{raised - timedelta(weeks=w):%Y-%m-%d}" for w in (1, 2, 3))
            day = f"\nRaised on a {raised:%A}. Earlier {raised:%A}s: {same}. All times are UTC."
        return f"[{sid}] SIGNAL\n{signal}{day}\n\n[{iid}] AVAILABLE\n{inventory}\n\nNot available: {', '.join(lack) or 'nothing is missing'}\n\n[{cid}] FIRST SCAN\n{unusual}{extra}\n\nStart the investigation."

    # ---------- main loop ----------
    def run(self):
        prompt = PROMPT.replace("{PLAYBOOKS}", playbooks.index(self.books)).replace("{CLASSES}", " | ".join(b["name"] for b in self.books.values()))
        system = prompt if self.use_predictions else _without_predictions(prompt)
        messages = [{"role": "user", "content": self._overview()}]
        repairs, answer, removed = 0, None, []
        for turn in range(1, MAX_TURNS + 1):
            if self.out_of_time():
                self._log("tool_error", tool="clock", error=f"the time limit of {MAX_MINUTES:g} minutes is reached")
                break
            reply = self.llm.ask(system, messages)
            messages.append({"role": "assistant", "content": reply})
            try:
                step = read_json(reply)
                actions = step.get("actions") or ([step] if step.get("tool") else [])
                if not actions:
                    raise ValueError("no actions")
            except (ValueError, AttributeError) as e:
                self._log("bad_reply", error=str(e), text=mask(reply)[:800])
                messages.append({"role": "user", "content": f"Could not read that ({e}). Reply with one JSON object with \"thought\" and \"actions\"."})
                continue
            thought = mask(step.get("thought", ""))
            self._log("thought", turn=turn, text=thought)
            self.say(f"\n[{turn}] {thought}")

            final = next((a for a in actions if isinstance(a, dict) and a.get("tool") == "conclude"), None)
            if final and len(actions) == 1:
                candidate = {k: v for k, v in final.items() if k != "tool"}
                # one plain question decides between incident and false alarm
                if candidate.get("verdict") in ("incident", "false_alarm") and candidate.get("harm") in ("yes", "no"):
                    candidate["verdict"] = "incident" if candidate["harm"] == "yes" else "false_alarm"
                problems = verifier.check_answer(candidate, self.evidence)
                groups = verifier.check_groups(candidate, self.ws.alerts)
                if groups:
                    problems["alert_groups"] = groups
                early = self._too_early(candidate) if repairs == 0 and turn < MAX_TURNS - 3 else None
                if (problems or early) and repairs < MAX_REPAIRS and turn < MAX_TURNS:
                    repairs += 1
                    self._log("sent_back", problems=problems, advice=early)
                    self.say(f"    checker sent the answer back: {len(problems)} claim problems" + (f"; {early}" if early else ""))
                    messages.append({"role": "user", "content": "The checker did not accept this.\n" + json.dumps(problems, indent=1) +
                                     (f"\n{early}" if early else "") + "\nFix the claim problems: quote exactly, or drop the claim. Open points only lower the confidence. Try to close them with one or two more checks, then conclude. Do not change a well supported verdict to undetermined because of them."})
                    continue
                self._log("conclusion", verdict=candidate.get("verdict"), suspect=candidate.get("suspect"), text=mask(candidate.get("summary", "")))
                removed = verifier.strip_bad(candidate, problems)
                answer = candidate
                break

            out = [self._do(a) for a in actions[:4] if isinstance(a, dict) and a.get("tool") != "conclude"]
            if final:
                out.append("conclude was ignored: it must be the only action in a message")
            left = MAX_TURNS - turn
            out.append(f"({left} turns left)" + (" Conclude now with what you have." if left <= 3 or self.out_of_time(0.7) else ""))
            messages.append({"role": "user", "content": "\n\n".join(out)})
        return self._finish(answer, removed)

    def _do(self, action):
        action = dict(action)
        name = action.pop("tool", "")
        self.calls += 1
        try:
            if name == "playbook":
                key = str(action.get("name", ""))
                text = playbooks.show(self.books, key)
                self.opened.append(key)
                self._log("playbook", name=key, title=self.books[key]["name"])
                self.say(f"    playbook {key}")
                return text
            if name == "open_suspect":
                sid = self.ledger.open(mask(action.get("title", "")), str(action.get("component", "")), mask(action.get("mechanism", "")))
                self._log("suspect", id=sid, **{k: mask(v) for k, v in action.items()})
                self.say(f"    suspect {sid}: {action.get('title')}")
                return f"opened {sid}"
            if name == "predict" and self.use_predictions:
                e = self.ledger.predict(**{k: v for k, v in action.items() if k in (
                    "suspect", "statement", "sql", "expect", "setup", "rival", "rival_expect")})
                self._log("prediction", **e)
                note = " (does not count, you already ran this query)" if e["peeked"] else ""
                rival = f", rival {e['rival']} {e['rival_result']}" if e.get("rival_result") else ""
                self.say(f"    {e['id']} sealed for {e['suspect']}: {e['statement']}\n        expected {e['expect']['op']} {e['expect']['value']}, got {e['value'][:80]} -> {e['result'].upper()}{rival}{note}")
                return f"[{e['evidence']}] {e['id']} for {e['suspect']}: {self.evidence.items[e['evidence']]['text']}{rival}{note}"
        except Exception as e:
            self._log("tool_error", tool=name, error=str(e)[:300])
            return f"{name} failed: {str(e)[:400]}"
        refused = len(self.tools.blocked)
        eid, text = self.tools.run(name, action)
        if len(self.tools.blocked) > refused:
            self._log("blocked", tool=name, error=mask(self.tools.blocked[-1]))
        if eid:
            self._flag(eid, text)
        self._log("tool", tool=name, args={k: mask(v) for k, v in action.items()}, evidence=eid, result=text[:1500])
        self.say(f"    {eid or 'error'} {name} {mask(str(action))[:130]}")
        return f"[{eid}] {name}\n{text}" if eid else text

    def _too_early(self, a):
        """One reminder if the agent wants to stop before its suspect was tested properly."""
        if not self.use_predictions or a.get("verdict") == "undetermined":
            return None
        sid = a.get("suspect")
        if sid not in self.ledger.suspects:
            return f"suspect {sid} was never opened"
        level, checks, failed = verifier.grade(json.loads(json.dumps(a)), self.ledger, self.evidence, self.ws)
        return ("Not proven yet: " + "; ".join(f"{c['check']} ({c['detail']})" for c in checks if not c["ok"])) if failed else None

    def _finish(self, answer, removed):
        if answer is None:
            answer = {"verdict": "undetermined", "summary": "The step budget ended before a cause could be proven.",
                      "missing_evidence": ["more investigation steps"], "claims": [], "causal_chain": []}
        level, checks, failed = verifier.grade(answer, self.ledger, self.evidence, self.ws)
        if not self.use_predictions:                    # ablation: the model rates itself
            level = str(answer.get("confidence", "LOW")).upper()
        proposed = answer.get("verdict")
        if level == "INSUFFICIENT" and self.use_predictions:
            answer["verdict"] = "undetermined"
            if proposed != "undetermined":              # keep it, but clearly as a lead and not as a diagnosis
                answer["unproven_lead"] = answer.pop("root_cause", None)
                answer["missing_evidence"] = list(answer.get("missing_evidence") or []) + [f"check not met: {f}" for f in failed]
        answer = json.loads(mask(json.dumps(answer, default=str)))
        self.impact = impact.measure(self.ws, answer)
        entries = list(self.ledger.entries)
        fix = None
        if self.use_predictions:                        # not needed for the ablation
            self._log("stage", text="Diagnosis finished. Preparing a proposed fix.")
            fix = json.loads(json.dumps(remedy.recommend(self, answer, level), default=str))
        have, lack = self.ws.sources()
        memory = psutil.Process().memory_info()
        result = {
            "incident": self.ws.folder.name, "signal": json.loads(mask(json.dumps(self.ws.signal))),
            "alerts": json.loads(mask(json.dumps(self.ws.alerts, default=str))), "repeated_alerts": detect.repeats(self.ws.alerts),
            "answer": answer, "impact": self.impact, "timeline": json.loads(mask(json.dumps(impact.timeline(self.ws, answer), default=str))),
            "recommendation": fix, "sources": {"available": have, "unavailable": lack}, "playbooks": list(dict.fromkeys(self.opened)), "suspicious_text": self.flags,
            "loops": [{"t": t["t"], "why": t.get("advice") or json.dumps(t.get("problems"))} for t in self.trace if t["kind"] in ("sent_back", "fix_sent_back")],
            "question": mask(self.question) if self.question else None, "confidence": level, "checks": checks,
            "removed_claims": removed, "suspects": [{**s, **self.ledger.score(i)} for i, s in self.ledger.suspects.items()],
            "predictions": entries, "evidence": list(self.evidence.items.values()),
            "status": "WAITING_FOR_ENGINEER",
            "safety": {"incident_files_unchanged": self.ws.untouched(), "prediction_chain_intact": self.ledger.intact(), "write_tools": 0, "blocked_requests": [mask(b) for b in self.tools.blocked]},
            "run": {"backend": self.llm.backend, "model": ", ".join(getattr(self.llm, "used", None) or [self.llm.version]), "temperature": self.llm.temperature if self.llm.backend == "openai" else "default",
                    "seconds": round(time.time() - self.t0, 1), "tool_calls": self.calls, **self.llm.usage,
                    "cpu_seconds": round(time.process_time() - self.cpu0, 1), "peak_memory_mb": round(getattr(memory, "peak_wset", memory.rss) / 1e6),
                    "external_services": [getattr(self.llm, "where", "none")]},
            "trace": self.trace,
        }
        self.ws.close()
        return result


def _without_predictions(prompt):
    """For the ablation: same agent, same tools, but no sealed predictions."""
    a, b = prompt.index("3. Test suspects"), prompt.index("# Find the cause")
    prompt = prompt[:a] + "3. Test suspects with more queries.\n4. When you are sure, call `conclude`.\n\n" + prompt[b:]
    a, b = prompt.index('{"tool": "predict"'), prompt.index('{"tool": "conclude", ...}')
    return (prompt[:a] + prompt[b:]).replace(" It needs passed predictions like any other suspect.", "").replace(
        "- You do not set the confidence. It is calculated.", '- Also give "confidence": "HIGH", "MEDIUM", "LOW" or "INSUFFICIENT".')
