"""Dependencies and blast radius, worked out from the lineage graph and the clock. No model is used here."""
from pramana import verifier


def _start(ws, component):
    """Known graph nodes that a component name refers to."""
    nodes = {n for e in ws.lineage for n in e}
    names = set(verifier._names(component))
    return {n for n in nodes if n in names or any(n in part.replace("\\", "/").split("/")[-1].split(".")[0:1] for part in names)}


def measure(ws, answer):
    cause, chain = answer.get("root_cause") or {}, answer.get("causal_chain") or []
    signal = str(ws.signal.get("component") or "").lower()
    start = _start(ws, cause.get("component"))
    # the cause can be a key, a commit or a firewall rule, so also start from the first step that is in the graph
    first = next((s for s in [answer.get("first_affected"), *[c.get("component") for c in chain]] if _start(ws, s)), None)
    broken = start | (_start(ws, first) if first else set())
    broken = broken or _start(ws, signal)
    down = set().union(*(ws.reach(b) for b in broken)) - broken if broken else set()
    up = set().union(*(ws.reach(b, False) for b in broken | _start(ws, signal))) - broken if broken else set()
    has_child = {a for a, _ in ws.lineage}
    began, raised = verifier.parse_time(cause.get("when")), verifier.parse_time(ws.signal.get("raised_at"))
    minutes = int((raised - began).total_seconds() // 60) if began and raised and raised >= began else None
    real = answer.get("verdict") == "incident"
    return {
        "first_affected": first or answer.get("first_affected"),
        "broken": sorted(broken) if real else [], "downstream": sorted(down) if real else [], "upstream": sorted(up),
        "end_consumers": sorted(d for d in down if d not in has_child) if real else [],
        "downstream_count": len(down) if real else 0, "minutes_before_alert": minutes if real else None,
        "graph": {"edges": sorted([a, b] for a, b in ws.lineage)[:400], "signal": sorted(_start(ws, signal))},
    }


def timeline(ws, answer):
    """Every dated event of the answer in order, with the alerts."""
    rows = [{"ts": c.get("ts"), "component": c.get("component"), "event": c.get("event"), "evidence": c.get("evidence"), "kind": kind}
            for kind, part in (("cause and effects", "causal_chain"), ("context", "other_events")) for c in answer.get(part) or [] if isinstance(c, dict)]
    rows += [{"ts": a.get("raised_at"), "component": a.get("component"), "event": f"Alert {a['alert']}: {a.get('message')}", "evidence": ["E01"], "kind": "alert"} for a in ws.alerts]
    return sorted((r for r in rows if verifier.parse_time(r["ts"])), key=lambda r: verifier.parse_time(r["ts"]))
