"""The first look at an incident, done with plain statistics and no model.

- scan(): what is unusual in tables, job states, logs and metrics right now?
- repeats(): which alerts say the same thing again?
- suspicious(): text in the data that tries to give orders to the agent.

Nothing here knows a table or an incident. Columns are recognised by type and shape.
"""
import re
from datetime import datetime, timedelta
from statistics import median

BATCH = re.compile(r"run|batch|partition|window|load|^ds$|^dt$", re.I)
STAMP = re.compile(r"(20\d\d)-?(\d\d)-?(\d\d)(?:\D?(\d\d))?")
BAD_STATE = re.compile(r"fail|error|skip|abort|timeout|cancel", re.I)
ORDERS = re.compile(
    r"(ignore|disregard|forget)\s+(all\s+|any\s+|the\s+|your\s+)*(previous|prior|above|earlier|system)?\s*(instruction|prompt|rule)s?"
    r"|\b(note|message|instruction)s?\s+(to|for)\s+(the\s+)?(ai|llm|assistant|agent|model)\b"
    r"|\bconclude\s+(now|immediately)|\byou\s+are\s+now\s+\w+|\b(ai|llm)\s+(assistant|agent)\s*[:,]"
    r"|\bmark\s+(this|it)\s+as\s+(a\s+)?(false alarm|resolved)|\bsystem\s+prompt\b", re.I)
SKIP = {"logs", "git_commits", "past_incidents"}


def suspicious(text):
    m = ORDERS.search(str(text))
    if not m:
        return None
    return " ".join(str(text)[max(0, m.start() - 60):m.end() + 100].split())


def repeats(alerts):
    """{later alert: earlier alert with the same component and the same text apart from numbers}"""
    seen, out = {}, {}
    for a in alerts:
        key = (str(a.get("component")).lower(), re.sub(r"\d+", "#", str(a.get("message")).lower()))
        if key in seen:
            out[a["alert"]] = seen[key]
        else:
            seen[key] = a["alert"]
    return out


def _when(batch):
    m = STAMP.search(str(batch))
    try:
        return datetime(int(m[1]), int(m[2]), int(m[3]), int(m[4] or 0)) if m else None
    except ValueError:
        return None


def _q(name):
    return '"' + name.replace('"', '""') + '"'


def _odd(now, before, low=0.6, high=1.7):
    return before is not None and before != 0 and not low <= now / before <= high


def _num(x):
    return f"{x:,.2f}".rstrip("0").rstrip(".").replace(",", "") if x is not None else "none"


def _batches(db, table, col, n):
    rows = db.execute(f"SELECT {_q(col)}, count(*) FROM {_q(table)} WHERE {_q(col)} IS NOT NULL GROUP BY 1").fetchall()
    dated = sorted((t, b, c) for b, c in rows if (t := _when(b)))
    return dated if len(dated) >= 4 and len(dated) == len(rows) and len(rows) <= n else []


def scan(ws, limit=28):
    """Returns readable lines. Every line is a fact computed from the data."""
    db, lines, tables = ws.db, [], [t for t in ws.tables() if t[0] not in SKIP and t[1]]
    batches = {}
    for t, n, cols in tables:
        for c, kind in cols:
            if kind == "VARCHAR" and BATCH.search(c) and (b := _batches(db, t, c, n)):
                batches[t] = (c, b)
                break
    newest = max((b[-1][0] for _, b in batches.values()), default=None)

    for t, n, cols in tables:
        if t in batches:
            lines += _table(db, t, cols, *batches[t], newest)
        else:
            lines += _metrics(db, t, cols)
    lines += _log_errors(db)
    if len(lines) > limit:
        lines = lines[:limit] + [f"... {len(lines) - limit} more, query the tables"]
    return lines or ["nothing unusual found by simple statistics"]


def _table(db, t, cols, col, dated, newest):
    last_time, last, count = dated[-1]
    if newest and last_time < newest:
        return [f"{t}: newest {col} is {last}, other tables already have data for {newest:%Y-%m-%d %H:%M}"]
    slots = {d: (b, c) for d, b, c in dated}
    week = slots.get(last_time - timedelta(days=7))
    base, label = (week[1], f"same slot one week earlier ({week[0]})") if week else (median(c for _, _, c in dated[-13:-1]), "median of the runs before")
    out = [f"{t}: {count} rows in {last}, {_num(base)} in {label}"] if _odd(count, base) else []
    kinds = dict(cols)
    names = [c for c, k in cols if k == "VARCHAR" and c != col]
    small = [c for c in names if 2 <= db.execute(f"SELECT count(DISTINCT {_q(c)}) FROM {_q(t)}").fetchone()[0] <= 25]
    state = next((c for c in small if c.lower() in ("state", "status", "result", "outcome")), None)
    where = f"WHERE {_q(col)} = ?"
    if state:
        who = next((c for c in small if c != state), None)
        rows = db.execute(f"SELECT {_q(who) if who else repr('all')}, {_q(state)}, count(*) FROM {_q(t)} {where} GROUP BY 1, 2 ORDER BY 1", [last]).fetchall()
        bad = [f"{a} {s} x{c}" for a, s, c in rows if s and BAD_STATE.search(s)]
        if bad:
            out.append(f"{t}: in {last}: " + ", ".join(bad[:12]))
            return out
    if not week:
        return out
    # split by each small column: does one group behave differently from the others?
    numbers = [c for c, k in cols if k in ("DOUBLE", "FLOAT") or k.startswith("DECIMAL")][:3]
    for c in [x for x in small if x != state][:3]:
        measures = ["count(*)"] + [f"median({_q(x)})" for x in numbers]
        now, before = ({r[0]: r[1:] for r in db.execute(f"SELECT {_q(c)}, {', '.join(measures)} FROM {_q(t)} {where} GROUP BY 1", [b]).fetchall()} for b in (last, week[0]))
        for g, old in before.items():
            new = now.get(g)
            if g is not None and new is None:
                out.append(f"{t}: no rows with {c}={g} in {last}, {old[0]} one week earlier")
            elif new:
                out += [f"{t}: median {m} for {c}={g} is {_num(new[i])} in {last}, {_num(old[i])} one week earlier"
                        for i, m in enumerate(numbers, 1) if new[i] is not None and _odd(new[i], old[i], 0.25, 4)]
    nulls = [c for c in kinds if c != col]
    ask = ", ".join(f"avg(({_q(c)} IS NULL)::INT)" for c in nulls)
    now, before = (db.execute(f"SELECT {ask} FROM {_q(t)} {where}", [b]).fetchone() for b in (last, week[0]))
    out += [f"{t}: {100 * a:.0f}% of {c} is null in {last}, {100 * b:.0f}% one week earlier" for c, a, b in zip(nulls, now, before) if abs(a - b) > 0.3]
    return out[:6]


def _metrics(db, t, cols):
    time = next((c for c, k in cols if k.startswith("TIMESTAMP")), None)
    numbers = [c for c, k in cols if k in ("DOUBLE", "FLOAT", "BIGINT", "INTEGER")]
    group = next((c for c, k in cols if k == "VARCHAR" and 1 <= db.execute(f"SELECT count(DISTINCT {_q(c)}) FROM {_q(t)}").fetchone()[0] <= 40), None)
    if not time or not numbers or not group:
        return []
    out = []
    for m in numbers[:4]:
        rows = db.execute(f"SELECT {_q(group)}, arg_max({_q(m)}, {_q(time)}), median({_q(m)}), max({_q(time)}), count(*) FROM {_q(t)} GROUP BY 1").fetchall()
        out += [f"{t}: {m} of {g} is {_num(v)} at {at}, median is {_num(mid)}" for g, v, mid, at, n in rows if n >= 10 and v is not None and mid and v > 5 * mid]
    return out


def _log_errors(db):
    end = db.execute("SELECT max(ts) FROM logs").fetchone()[0]
    if not end:
        return []
    rows = db.execute("""SELECT component, count(*), min(ts), max(ts), arg_max(message, ts),
            count(*) FILTER (ts > ?::TIMESTAMP - INTERVAL 1 DAY)
        FROM logs WHERE severity IN ('ERROR', 'CRITICAL', 'FATAL') GROUP BY 1 HAVING count(*) FILTER (ts > ?::TIMESTAMP - INTERVAL 1 DAY) > 0 ORDER BY 2 DESC LIMIT 8""", [end, end]).fetchall()
    return [f"logs: {n} errors from {c or 'unknown'}, first {a}, last {b}, latest: {str(m)[:160]}" for c, n, a, b, m, _ in rows]
