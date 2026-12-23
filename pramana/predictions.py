"""Suspects and their sealed predictions. This is the main idea of the project.

A suspect is one possible explanation. To support it, the agent must say what a query WILL
return if the suspect is guilty. We write that down with a hash first, and only then run it.
Python decides if the prediction came true, not the model.
"""
import hashlib
import json
import math

import sqlglot

OPS = {
    "==": lambda a, b: math.isclose(a, b, rel_tol=1e-9) if _num(a, b) else str(a) == str(b),
    "!=": lambda a, b: not OPS["=="](a, b),
    ">": lambda a, b: a > b, ">=": lambda a, b: a >= b,
    "<": lambda a, b: a < b, "<=": lambda a, b: a <= b,
    "between": lambda a, b: b[0] <= a <= b[1],
}


def _num(*xs):
    return all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in xs)


def _plain(v):
    """DuckDB can give Decimal, bool or datetime. Make them easy to compare."""
    if v is None or isinstance(v, (int, float, str)):
        return int(v) if isinstance(v, bool) else v
    try:
        return float(v)
    except (TypeError, ValueError):
        return str(v)


def holds(value, rule):
    value, target = _plain(value), rule["value"]
    if value is None:
        return False
    target = [_plain(t) for t in target] if isinstance(target, list) else _plain(target)
    if isinstance(value, str) and _num(target):
        value = float(value)
    return bool(OPS[rule["op"]](value, target))


def check_rule(rule):
    if not isinstance(rule, dict) or rule.get("op") not in OPS or "value" not in rule:
        raise ValueError(f"expect must look like {{\"op\": \">\", \"value\": 0}}, op one of {list(OPS)}")
    if rule["op"] == "between" and not (isinstance(rule["value"], list) and len(rule["value"]) == 2):
        raise ValueError("between needs value [low, high]")


def normal(sql):
    try:
        return sqlglot.parse_one(sql, read="duckdb").sql(dialect="duckdb", normalize=True, comments=False)
    except Exception:
        return " ".join(sql.lower().split())


class Ledger:
    """Append-only list. Each entry stores the hash of the one before it."""

    def __init__(self, workspace, evidence):
        self.ws, self.evidence = workspace, evidence
        self.suspects = {}
        self.entries = []
        self.seen_sql = set()        # queries whose answer the agent already knows
        self.last_hash = "0" * 64
        self.open("Nothing is broken: normal behaviour, a problem that already fixed itself, or a wrong alert rule", "alert", "")

    def open(self, title, component, mechanism):
        sid = f"S{len(self.suspects)}"
        self.suspects[sid] = {"id": sid, "title": title, "component": component, "mechanism": mechanism}
        return sid

    def _seal(self, body):
        text = json.dumps(body, sort_keys=True, default=str)
        self.last_hash = hashlib.sha256((self.last_hash + text).encode()).hexdigest()
        return self.last_hash

    def predict(self, suspect, statement, sql, expect, setup=(), rival=None, rival_expect=None):
        if suspect not in self.suspects:
            raise ValueError(f"unknown suspect {suspect}, open it first")
        check_rule(expect)
        if rival is not None:
            if rival not in self.suspects or rival == suspect:
                raise ValueError(f"unknown rival {rival}")
            check_rule(rival_expect)
        self.ws.check_select(sql)
        setup = [setup] if isinstance(setup, str) else list(setup or [])
        key = normal(sql) + "|" + "|".join(normal(s) for s in setup)
        entry = {"id": f"P{len(self.entries) + 1:02d}", "suspect": suspect, "statement": statement, "sql": sql, "setup": setup,
                 "expect": expect, "rival": rival, "rival_expect": rival_expect, "prev_hash": self.last_hash,
                 "peeked": key in self.seen_sql}
        entry["seal"] = self._seal(entry)            # sealed here, before the query runs
        self.seen_sql.add(key)
        try:
            value = self.ws.scalar(sql, setup)
            entry["value"] = str(_plain(value))
            ok = holds(value, expect)
            entry["result"] = "passed" if ok else "failed"
            if rival is not None:
                rival_ok = holds(value, rival_expect)
                # a test only separates two suspects if they cannot both be right about it
                entry["rival_result"] = "tie" if ok == rival_ok else ("failed" if ok else "passed")
        except Exception as e:                       # a broken query proves nothing
            entry["result"], entry["value"] = "error", str(e)[:300]
        self.entries.append(entry)
        entry["evidence"], _ = self.evidence.add(
            "prediction", f"{entry['id']} for {suspect}: {statement}\nsetup: {' ; '.join(setup) or '-'}\nsql: {sql}\nexpected {expect}",
            f"actual value = {entry['value']} -> {entry['result']}")
        return entry

    def score(self, sid):
        """Only fair tests count: sealed before the answer was known, and the query worked."""
        s = {"passed": 0, "failed": 0, "beaten": 0}
        for e in self.entries:
            if e["peeked"] or e["result"] == "error":
                continue
            if e["suspect"] == sid:
                s[e["result"]] += 1
                s["beaten"] += e.get("rival_result") == "passed"
            elif e.get("rival") == sid and e.get("rival_result") in ("passed", "failed"):
                s["beaten"] += e["rival_result"] == "failed"
        return s

    def weakened(self, sid):
        """A rival is weakened if it failed its own prediction or lost a head-to-head test."""
        s = self.score(sid)
        return s["failed"] > 0 or s["beaten"] > 0

    def intact(self):
        """Recompute the chain, to show that no prediction was edited later."""
        prev = "0" * 64
        for e in self.entries:
            body = {k: e[k] for k in ("id", "suspect", "statement", "sql", "setup", "expect", "rival", "rival_expect", "prev_hash", "peeked")}
            prev = hashlib.sha256((prev + json.dumps(body, sort_keys=True, default=str)).encode()).hexdigest()
            if prev != e["seal"]:
                return False
        return True
