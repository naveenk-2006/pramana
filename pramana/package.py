"""The approval package: one JSON document with everything an engineer needs to decide.

The fields are described in docs/approval_package.schema.json. This file only rearranges what the
investigation already found, it adds no new statement.
"""
from datetime import datetime, timezone

SCHEMA_VERSION = "1.0"
OPTIONS = ["approve", "reject", "request_investigation"]


def _ids(x):
    return [x] if isinstance(x, str) else list(x or [])


def build(r):
    a, impact, run = r["answer"], r.get("impact") or {}, r.get("run") or {}
    cause = a.get("root_cause") if a.get("verdict") == "incident" else None
    ruled = {str(x.get("suspect")): x.get("why") for x in a.get("ruled_out") or [] if isinstance(x, dict)}
    fix = dict(r.get("recommendation") or {})
    fix["impacted_components"] = impact.get("downstream", [])
    trace = r.get("trace") or []
    return {
        "schema_version": SCHEMA_VERSION,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "incident": {
            "id": r["incident"], "verdict": a.get("verdict"), "summary": a.get("summary"), "failure_class": a.get("domain"),
            "severity": {"level": a.get("severity"), "reason": a.get("severity_reason"), "factors": a.get("severity_factors") or {},
                         "measured": {k: impact.get(k) for k in ("downstream_count", "end_consumers", "minutes_before_alert")}},
            "symptom": a.get("symptom") or r["signal"].get("message"), "first_affected_component": impact.get("first_affected"),
            "affected_components": sorted({*impact.get("broken", []), *impact.get("downstream", [])}), "impact": a.get("impact"),
        },
        "signal": {"alerts": r.get("alerts") or [r["signal"]], "groups": a.get("alert_groups") or [], "repeated_alerts": r.get("repeated_alerts") or {}},
        "root_cause": cause, "unproven_lead": a.get("unproven_lead"), "causal_chain": a.get("causal_chain") or [],
        "timeline": r.get("timeline") or [],
        "hypotheses": [{"id": s["id"], "title": s["title"], "component": s.get("component"),
                        "outcome": ("not proven" if a.get("verdict") == "undetermined" else "accepted") if s["id"] == a.get("suspect") else "rejected" if s["id"] in ruled or s["failed"] or s["beaten"] else "open",
                        "reason": ruled.get(s["id"]), "predictions_passed": s["passed"], "predictions_failed": s["failed"]} for s in r.get("suspects") or []],
        "claims": a.get("claims") or [],
        "dependencies": {"upstream": impact.get("upstream", []), "downstream": impact.get("downstream", [])},
        "confidence": {"level": r["confidence"], "checks": r.get("checks") or [], "set_by": "code checklist, not the model"},
        "limits": {"missing_evidence": a.get("missing_evidence") or [], "unavailable_sources": (r.get("sources") or {}).get("unavailable", []),
                   "assumptions": a.get("assumptions") or [], "removed_claims": r.get("removed_claims") or []},
        "recommendation": fix,
        "investigation": {"steps": len(trace), "tool_calls": run.get("tool_calls"), "loops": r.get("loops") or [],
                          "sources_used": sorted({e["tool"] for e in r.get("evidence") or []}), "playbooks": r.get("playbooks") or [],
                          "suspicious_text": r.get("suspicious_text") or [], "blocked_requests": (r.get("safety") or {}).get("blocked_requests", []),
                          "predictions": r.get("predictions") or [], "trace_file": "trace.jsonl"},
        "evidence": [{"id": e["id"], "tool": e["tool"], "request": e["request"], "sha256": e["sha256"], "text": e["text"]} for e in r.get("evidence") or []],
        "approval": {"status": r["status"], "options": OPTIONS, "decision": None, "applied_by_agent": False},
        "usage": run,
    }
