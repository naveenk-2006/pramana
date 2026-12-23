"""The investigation loop.

One agent, no fixed stages. The model decides what to look at. This file only keeps the
books: evidence ids, sealed predictions, the step budget and the final checks.
"""
import json
import time
from datetime import timedelta
from pathlib import Path

from pramana import verifier
from pramana.evidence import EvidenceStore, mask
from pramana.llm import read_json
from pramana.predictions import Ledger
from pramana.tools import Tools
from pramana.workspace import Workspace

PROMPT = (Path(__file__).parent / "prompts/investigator.md").read_text(encoding="utf-8")
MAX_TURNS = 24
MAX_REPAIRS = 3


class Investigation:
    def __init__(self, folder, llm, say=print, use_predictions=True):
        self.ws = Workspace(folder)
        self.llm, self.say = llm, say
        self.use_predictions = use_predictions          # switched off only for the ablation in eval/
        self.evidence = EvidenceStore()
        self.ledger = Ledger(self.ws, self.evidence)
        self.tools = Tools(self.ws, self.evidence, self.ledger)
        self.trace, self.calls = [], 0
        self.t0 = time.time()

    def _log(self, kind, **data):
        self.trace.append({"t": round(time.time() - self.t0, 1), "kind": kind, **data})

    # ---------- first message ----------
    def _overview(self):
        sid, signal = self.evidence.add("signal", "the signal", json.dumps(self.ws.signal, indent=1, ensure_ascii=False))
        tables = "\n".join(f"{t} ({n} rows): " + ", ".join(f"{c} {k}" for c, k in cols) for t, n, cols in self.ws.tables())
        files = "\n".join(n for n, _ in self.ws.files())
        notes = "\n".join(self.ws.notes)
        iid, inventory = self.evidence.add("inventory", "what is available",
                                           f"TABLES\n{tables}\n\nFILES\n{files}" + (f"\n\nPROBLEMS\n{notes}" if notes else ""))
        raised = verifier.parse_time(signal)
        day = ""
        if raised:                                      # models are bad at weekdays, so give them the dates
            same = ", ".join(f"{raised - timedelta(weeks=w):%Y-%m-%d}" for w in (1, 2, 3))
            day = f"\nRaised on a {raised:%A}. Earlier {raised:%A}s: {same}. All times are UTC."
        return f"[{sid}] SIGNAL\n{signal}{day}\n\n[{iid}] AVAILABLE\n{inventory}\n\nStart the investigation."

    # ---------- main loop ----------
    def run(self):
        system = PROMPT if self.use_predictions else _without_predictions(PROMPT)
        messages = [{"role": "user", "content": self._overview()}]
        repairs, answer, removed = 0, None, []
        for turn in range(1, MAX_TURNS + 1):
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
                early = self._too_early(candidate) if repairs == 0 and turn < MAX_TURNS - 3 else None
                if (problems or early) and repairs < MAX_REPAIRS and turn < MAX_TURNS:
                    repairs += 1
                    self._log("sent_back", problems=problems, advice=early)
                    self.say(f"    checker sent the answer back: {len(problems)} claim problems" + (f"; {early}" if early else ""))
                    messages.append({"role": "user", "content": "The checker did not accept this.\n" + json.dumps(problems, indent=1) +
                                     (f"\n{early}" if early else "") + "\nFix the claim problems: quote exactly, or drop the claim. Open points only lower the confidence. Try to close them with one or two more checks, then conclude. Do not change a well supported verdict to undetermined because of them."})
                    continue
                removed = verifier.strip_bad(candidate, problems)
                answer = candidate
                break

            out = [self._do(a) for a in actions[:4] if isinstance(a, dict) and a.get("tool") != "conclude"]
            if final:
                out.append("conclude was ignored: it must be the only action in a message")
            left = MAX_TURNS - turn
            out.append(f"({left} turns left)" + (" Conclude now with what you have." if left <= 3 else ""))
            messages.append({"role": "user", "content": "\n\n".join(out)})
        return self._finish(answer, removed)

    def _do(self, action):
        action = dict(action)
        name = action.pop("tool", "")
        self.calls += 1
        try:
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
        eid, text = self.tools.run(name, action)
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
        result = {
            "incident": self.ws.folder.name, "signal": json.loads(mask(json.dumps(self.ws.signal))),
            "answer": json.loads(mask(json.dumps(answer, default=str))), "confidence": level, "checks": checks,
            "removed_claims": removed, "suspects": [{**s, **self.ledger.score(i)} for i, s in self.ledger.suspects.items()],
            "predictions": self.ledger.entries, "evidence": list(self.evidence.items.values()),
            "status": "WAITING_FOR_ENGINEER",
            "safety": {"incident_files_unchanged": self.ws.untouched(), "prediction_chain_intact": self.ledger.intact(), "write_tools": 0},
            "run": {"backend": self.llm.backend, "model": self.llm.version, "temperature": self.llm.temperature if self.llm.backend == "openai" else "default",
                    "seconds": round(time.time() - self.t0, 1), "tool_calls": self.calls, **self.llm.usage},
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
