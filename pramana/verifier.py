"""Checks the final answer. No model is used in this file.

1. Every claim must cite evidence ids that exist, with a quote that is really in them.
2. Numbers written in a claim must appear in the cited evidence.
3. Confidence comes from a fixed checklist, never from the model.
"""
import re
from datetime import datetime

NUMBER = re.compile(r"(?<![\w.\-/:])\d[\d,]*(?:\.\d+)?(?![\w\-/:]|\.\d)")
ORIGINS = ("change", "expiry", "source_data", "cloud_service", "external_event")
STAMP = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d)?Z?")


def squash(text):
    return re.sub(r"[\s\"'`]+", " ", str(text)).strip().lower()


def _numbers(text):
    """{number as written: value}"""
    out = {}
    for m in NUMBER.findall(STAMP.sub(" ", str(text))):
        try:
            out[m.replace(",", "")] = float(m.replace(",", ""))
        except ValueError:
            pass
    return out


def parse_time(text):
    m = STAMP.search(str(text or ""))
    if not m:
        return None
    raw = m.group(0).replace("T", " ").rstrip("Z")
    return datetime.strptime(raw, "%Y-%m-%d %H:%M:%S" if raw.count(":") == 2 else "%Y-%m-%d %H:%M")


def check_claim(claim, evidence, now=False):
    """Returns a list of problems. Empty means the claim is fine. now: records of past incidents are no proof."""
    ids = claim.get("evidence") or []
    ids = [ids] if isinstance(ids, str) else ids
    missing = [i for i in ids if not evidence.has(i)]
    if not ids:
        return ["cites no evidence"]
    if missing:
        return [f"cites {', '.join(map(str, missing))} which does not exist"]
    text = "\n".join(evidence.text(i) for i in ids)
    problems = []
    quote = squash(claim.get("quote", ""))
    if len(quote) < 3:
        problems.append("has no quote")
    elif quote not in squash(text):
        problems.append(f"quote not found in {', '.join(ids)}: \"{claim['quote'][:120]}\"")
    elif now and quote not in squash("\n".join(evidence.about_now(i) for i in ids)):
        problems.append("this quote is about a past incident, which proves nothing about this one. Find evidence from this incident")
    known = _numbers(text.replace("|", " ")).values()
    for raw, n in _numbers(claim.get("text") or claim.get("event") or claim.get("what") or "").items():
        # len 3+: "the 0400 run" is fine if the evidence has run_20261215_0400
        if n >= 10 and not (len(raw) >= 3 and raw in text) and not any(abs(n - k) <= 0.005 * n for k in known):
            problems.append(f"number {raw} is not in {', '.join(ids)}")
    return problems


GROUP_KINDS = ("main", "independent", "false_alarm", "unknown")


def check_groups(answer, alerts):
    """With several alerts, each one must be in exactly one group."""
    if len(alerts) < 2:
        return []
    groups = [g for g in answer.get("alert_groups") or [] if isinstance(g, dict)]
    placed = [a for g in groups for a in g.get("alerts") or []]
    ids = [a["alert"] for a in alerts]
    problems = [f"alert {a} is in no group" for a in ids if a not in placed]
    problems += [f"alert {a} is in more than one group" for a in ids if placed.count(a) > 1]
    problems += [f"unknown alert {a}" for a in placed if a not in ids]
    return problems + [f"group kind must be one of {', '.join(GROUP_KINDS)}" for g in groups if g.get("kind") not in GROUP_KINDS]


def check_answer(answer, evidence):
    """Problems for each claim and causal chain step, as {label: [problems]}."""
    found = {}
    for part in ("causal_chain", "claims"):
        for i, c in enumerate(answer.get(part) or [], 1):
            p = check_claim(c, evidence, now=part == "causal_chain")
            if p:
                found[f"{part}[{i}]"] = p
    if answer.get("verdict") == "incident":
        p = check_claim(answer.get("root_cause") or {}, evidence, now=True)
        if p:
            found["root_cause"] = p
    return found


def strip_bad(answer, problems):
    """Drop claims that still fail after the agent had its chance to fix them."""
    removed = []
    factors = answer.get("severity_factors")
    if isinstance(factors, dict):                       # a factor without proof is dropped, it is not worth another round
        answer["severity_factors"] = {k: v for k, v in factors.items() if isinstance(v, dict) and v.get("evidence")}
    for part in ("causal_chain", "claims"):
        keep = []
        for i, c in enumerate(answer.get(part) or [], 1):
            label = f"{part}[{i}]"
            if label in problems:
                removed.append({"where": label, "text": c.get("text") or c.get("event"), "problems": problems[label]})
            else:
                keep.append(c)
        answer[part] = keep
    return removed


def _names(component):
    """'sa-partner key k-51f0' -> the parts that look like real names, or the whole text."""
    text = str(component or "").lower().strip()
    return [w for w in re.split(r"[\s,()/]+", text) if re.search(r"\w[-_.]\w", w)] or ([text] if text else [])


def _linked(ws, evidence, a, b):
    """Two steps are linked if lineage connects them, or one single piece of evidence names both."""
    texts = [evidence.text(e).lower() for e, item in evidence.items.items() if item["tool"] not in ("inventory", "scan")]
    for x in _names(a):
        reach = ws.reach(x)
        for y in _names(b):
            if x in y or y in x or y in reach or any(x in t and y in t for t in texts):
                return True
    return False


def grade(answer, ledger, evidence, ws):
    """The confidence checklist. Returns (level, checks, missing)."""
    sid = answer.get("suspect")
    chain = answer.get("causal_chain") or []
    false_alarm = answer.get("verdict") == "false_alarm"
    cause = answer.get("root_cause") or {}
    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    add("Claims are backed by retrieved evidence", (false_alarm or not check_claim(cause, evidence, now=True)) and len(answer.get("claims") or []) >= 2 and (false_alarm or len(chain) >= 2),
        f"{len(answer.get('claims') or [])} claims and {len(chain)} chain steps verified")

    s = ledger.score(sid) if sid in ledger.suspects else {"passed": 0, "failed": 0, "beaten": 0}
    add("At least two sealed predictions came true", s["passed"] >= 2, f"{s['passed']} passed, {s['failed']} failed for {sid}")
    add("No sealed prediction failed", s["passed"] > 0 and s["failed"] == 0 and s["beaten"] == 0,
        f"{s['failed']} failed, {s['beaten']} lost against a rival")

    # S0 says the same thing as a false alarm, so it is no rival to one
    rivals = [r for r in ledger.suspects if r != sid and not (false_alarm and r == "S0")]
    beaten = [r for r in rivals if ledger.weakened(r)]
    unbeaten = [r for r in rivals if r not in beaten]
    add("The main rival explanation was refuted", beaten, f"refuted: {', '.join(beaten) or 'none'}; still open: {', '.join(unbeaten) or 'none'}")

    if not false_alarm:
        add("The event that started it is known", cause.get("origin") in ORIGINS, f"origin: {cause.get('origin') or 'not given'}")
        times = [parse_time(c.get("ts")) for c in chain]
        known = [t for t in times if t]
        first_ok = bool(chain) and times[0] is not None and _time_in_evidence(chain[0], evidence)
        add("The cause comes before its effects", first_ok and len(known) >= 2 and known == sorted(known),
            "time of the first step is in its evidence and the steps are in order" if first_ok else "time of the cause is not proven")
        parts = [c.get("component") for c in chain]
        gaps = [f"{a} -> {b}" for a, b in zip(parts, parts[1:]) if not _linked(ws, evidence, a, b)]
        add("A dependency path joins cause and symptom", len(parts) >= 2 and not gaps, "gaps: " + ", ".join(gaps) if gaps else "every step is linked")

    must = [c["ok"] for c in checks[:2]]
    failed = [c["check"] for c in checks if not c["ok"]]
    unknown = not false_alarm and cause.get("origin") not in ORIGINS
    if answer.get("verdict") == "undetermined" or unknown or sid not in ledger.suspects or not all(must):
        level = "INSUFFICIENT"
    elif not failed:
        level = "HIGH"
    else:
        level = "MEDIUM" if len(failed) == 1 else "LOW"
    return level, checks, failed


def _time_in_evidence(step, evidence):
    want = parse_time(step.get("ts"))
    ids = step.get("evidence") or []
    ids = [ids] if isinstance(ids, str) else ids
    stamps = [parse_time(m) for i in ids if evidence.has(i) for m in STAMP.findall(evidence.text(i))]
    return any(t and abs((t - want).total_seconds()) < 60 for t in stamps)
