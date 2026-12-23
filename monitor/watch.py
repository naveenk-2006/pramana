"""The monitor of the live platform. After every run it reads the tables, job states and logs and raises alerts.

It knows nothing about the faults we can inject and no table by name. Every number is compared with the same time one
week earlier, and it is only strange if the change is much bigger than the usual changes of that same number.
It is plain statistics without a model, and it only reads.
"""
import math
import re
from datetime import datetime, timedelta
from statistics import pstdev

import yaml

WEEK = timedelta(days=7)
SIGMA, MIN_HISTORY = 4.5, 20
NUMBERS = ("BIGINT", "INTEGER", "DOUBLE")


def _time(run_id):
    m = re.search(r"(\d{8})_(\d{4})", run_id)
    return datetime.strptime(m[1] + m[2], "%Y%m%d%H%M")


def _text(x):
    return f"{x:.2f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


def _strange(series, run, step, floor):
    """series: {time: value}. Returns how many usual changes the newest change is worth, or 0 if it is normal."""
    changes = {t: step(v, series[t - WEEK]) for t, v in series.items() if t - WEEK in series}
    now = changes.pop(run, None)
    if now is None or len(changes) < MIN_HISTORY:
        return 0
    usual = max(pstdev(changes.values()), 0.02)
    return abs(now) / usual if abs(now) > max(SIGMA * usual, floor) else 0


def _ratio(a, b):
    return math.log((a + 1) / (b + 1))


def _table(db, table, columns, run_id, now):
    """All findings of one table: (kind, strength, message)."""
    run, week, out = _time(run_id), _time(run_id) - WEEK, []
    runs = {_time(r): n for r, n in db.execute(f"SELECT run_id, count(*) FROM {table} GROUP BY 1").fetchall()}
    if run not in runs:
        return [("empty", 99, f"{table} has no rows for {run_id}.")] if len(runs) >= MIN_HISTORY else []

    def look(name, rows, whole=True, floor=0.3):
        series = {_time(r): float(v) for r, v in rows if v is not None}
        a, b = series.get(run, 0), series.get(week, 0)
        if whole and abs(a - b) < 3.5 * math.sqrt(max(a, b)):     # small counts jump by chance, for example on Sunday night
            return
        if s := _strange(series, run, _ratio, floor):
            out.append(("numbers", s, f"{name} is {_text(series[run])} in {run_id}, one week earlier it was {_text(series[week])}."))

    kinds = dict(columns)
    look(f"Number of rows in {table}", [(f"run_{t:%Y%m%d_%H%M}", n) for t, n in runs.items()])
    numbers = [c for c, k in columns if k in NUMBERS and not c.endswith("_id")]
    for c in numbers:
        look(f"{c} in {table}", db.execute(f"SELECT run_id, sum({c}) FROM {table} GROUP BY 1").fetchall(), kinds[c] != "DOUBLE")
    for g in [c for c, k in columns if k == "VARCHAR" and c != "run_id"]:
        groups = [x for (x,) in db.execute(f"SELECT DISTINCT {g} FROM {table} WHERE {g} IS NOT NULL LIMIT 26").fetchall()]
        if not 2 <= len(groups) <= 25:
            continue
        for what, sql in [("Number of rows", "count(*)")] + [(c, f"median({c})" if k == "DOUBLE" else f"sum({c})") for c, k in columns if c in numbers]:
            found = {}
            few = " HAVING count(*) >= 10" if "median" in sql else ""
            for r, x, v in db.execute(f"SELECT run_id, {g}, {sql} FROM {table} WHERE {g} IS NOT NULL GROUP BY 1, 2{few}").fetchall():
                found.setdefault(x, {})[_time(r)] = v
            for x, series in found.items():
                if "median" not in sql:                       # a group that is gone counts as zero
                    series = {t: series.get(t, 0) for t in runs}
                look(f"{what} for {g} {x} in {table}", [(f"run_{t:%Y%m%d_%H%M}", v) for t, v in series.items()], "median" not in sql, 1.1 if "median" in sql else 0.6)

    for c, kind in columns:
        if c == "run_id":
            continue
        rows = db.execute(f"SELECT run_id, count(*), count({c}), count(DISTINCT {c}) FROM {table} GROUP BY 1").fetchall()
        empty = {_time(r): 1 - filled / n for r, n, filled, _ in rows}
        share = max(empty[run], empty.get(week, 0))
        chance = 3 * math.sqrt(2 * share * (1 - share) / runs[run])
        if s := _strange(empty, run, lambda a, b: a - b, max(0.1, chance)):
            out.append(("empty values", s, f"{100 * empty[run]:.0f}% of {c} in {table} is empty in {run_id}, one week earlier it was {100 * empty[week]:.0f}%."))
        twice = {_time(r): filled - different for r, _, filled, different in rows}
        if twice.pop(run) > 0.02 * runs[run] and len(twice) >= MIN_HISTORY and not any(twice.values()):
            out.append(("repeated values", 50, f"{c} in {table} has repeated values in {run_id}. It was always unique before."))
        if kind == "TIMESTAMP":
            late = db.execute(f"SELECT count(*) FROM {table} WHERE run_id = ? AND {c} > ?", [run_id, now]).fetchone()[0]
            if late:
                out.append(("time", 50, f"{late} rows of {table} in {run_id} have a {c} in the future."))
    return out


def check(db, jobs, logs, rules, now):
    """One look at the platform. jobs: rows of the run history, rules: text of the freshness rules.
    Returns alerts, the most serious first and at most three. No alert means that everything looks normal."""
    alerts, last = [], max(j[0] for j in jobs)
    current = [j for j in jobs if j[0] == last]
    state = {j[1]: j[5] for j in current}                         # the last attempt wins
    order = {j[1]: i for i, j in enumerate(current)}
    recent = now - _time(last) < timedelta(hours=4)

    failed = [t for t, s in state.items() if s == "failed"]
    if failed and recent:
        alerts.append(("composer", failed[0], f"{', '.join(failed)} failed in {last}, all attempts."))
    if recent:
        tables = {}
        for t, c, k in db.execute("""SELECT table_name, column_name, data_type FROM information_schema.columns JOIN information_schema.tables USING (table_name)
                                     WHERE table_type = 'BASE TABLE' ORDER BY table_name, ordinal_position""").fetchall():
            tables.setdefault(t, []).append((c, k))
        best = {}
        for t, columns in tables.items():
            if "run_id" in [c for c, _ in columns]:
                for kind, strength, text in _table(db, t, columns, last, now):
                    rank = (order.get(t, -1), strength)            # the table closest to the people who use the data
                    if kind not in best or rank > best[kind][0]:
                        best[kind] = (rank, t, text)
        for kind in ("empty", "numbers", "repeated values", "empty values", "time"):
            if kind in best and not (kind == "numbers" and "empty" in best):
                alerts.append(("data-monitor", best[kind][1], best[kind][2]))
        stamp = _time(last).strftime("%Y-%m-%dT%H:%M:%SZ")
        for t in dict.fromkeys(r["labels"]["task_id"] for r in logs if r["severity"] == "ERROR" and r["timestamp"] >= stamp and state.get(r["labels"]["task_id"]) == "success"):
            alerts.append(("log-alert", t, f"ERROR log seen in {t} during {last}."))
    if not failed or not recent:
        for table, rule in (yaml.safe_load(rules) or {}).items():
            done = max((j[4] for j in jobs if j[1] == table and j[5] == "success"), default=None)
            age = done and int((now - done).total_seconds() // 60)
            if done and age > rule["max_age_minutes"]:
                alerts.append(("freshness-monitor", table, f"Freshness check failed: {table} is {age} minutes old, limit is {rule['max_age_minutes']} minutes."))
    return [{"source": s, "component": c, "message": m} for s, c, m in alerts[:3]]
