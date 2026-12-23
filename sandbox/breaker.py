"""Break the running parcel platform yourself. Used by the "Break something" screen of the web app.

You choose what breaks and where. Nothing here raises an alarm: the monitor has to notice the problem by itself.
What you chose is returned as `truth`. It is never written into the folder that the agent gets.
"""
import random
from datetime import timedelta

import yaml

from sandbox.faults import FATIMA, RAHUL
from sandbox.platform import HUBS, STEP, TEMPLATE, TaskError

CITY = {"BLR": "Bengaluru", "DEL": "Delhi", "BOM": "Mumbai", "MAA": "Chennai", "HYD": "Hyderabad"}
HUB_LIST = [(h.lower(), CITY[h], f"ingest_scans_{h.lower()}") for h in HUBS]
PEOPLE = [RAHUL, FATIMA, ("Karthik Iyer", "karthik"), ("Asha Pillai", "asha")]


def _hub_scans(p, hub, onset, edit):
    p.transform_scans = lambda rows, ctx: edit(rows) if ctx["now"] >= onset and ctx["task"].endswith(hub) else rows


def _fail(p, tasks, start, text):
    def hook(ctx):
        if ctx["start"] >= start:
            raise TaskError(text)
    for t in tasks:
        p.hooks[t] = hook


# ---------- one function for each kind of fault: (platform, place, first bad run) ----------
def ids(p, hub, onset):
    prefix = p.rng.choice(["000", hub.upper() + "-", "S"])
    _hub_scans(p, hub, onset, lambda rows: [[r[0], prefix + r[1], *r[2:]] for r in rows])
    return f"{CITY[hub.upper()]} puts \"{prefix}\" in front of every shipment id"


def twice(p, hub, onset):
    _hub_scans(p, hub, onset, lambda rows: rows + [list(r) for r in rows])
    return f"{CITY[hub.upper()]} sends every scan two times"


def clock(p, hub, onset):
    hours = p.rng.choice([5.5, 7, 9])
    _hub_scans(p, hub, onset, lambda rows: [[*r[:4], r[4] + timedelta(hours=hours), *r[5:]] for r in rows])
    return f"The scanners in {CITY[hub.upper()]} run {hours:g} hours ahead"


def lost(p, hub, onset):
    _hub_scans(p, hub, onset, lambda rows: rows[:len(rows) // 5])
    return f"{CITY[hub.upper()]} sends only one in five scans"


def grams(p, hub, onset):
    def change(rows, ctx):
        return [[*r[:3], round(r[3] * 1000), *r[4:]] if r[1] == hub.upper() and ctx["now"] >= onset else r for r in rows]
    p.transform_shipments = change
    return f"Weights from {CITY[hub.upper()]} arrive in grams instead of kilograms"


def price(p, service, onset):
    factor = p.rng.choice([10, 100, 0.1])

    def change(rows, ctx):
        return [[s, h, round(v * factor, 2), r] if s == service.upper() and ctx["now"] >= onset else [s, h, v, r] for s, h, v, r in rows]
    p.transform_rates = change
    return f"The partner sends {service.capitalize()} prices multiplied by {factor:g}"


CODE = {"fct_revenue": (" AND r.zone = p.hub\n", "", "The price lookup no longer checks the zone, so every shipment is billed five times"),
        "stg_scans": ("  AND (status IS NULL OR status <> 'TEST')", "  AND status <> 'TEST'", "The test filter now also throws away scans without a status"),
        "mart_hub_sla": ("WHERE e.run_id = '{{ run_id }}'", "WHERE e.run_id = '{{ run_id }}' AND e.status = 'ARRIVED'", "The hub table now counts only scans with the status ARRIVED"),
        "mart_revenue": ("WHERE run_id = '{{ run_id }}'", "WHERE run_id = '{{ run_id }}' AND service <> 'EXPRESS'", "The revenue table now leaves out all Express shipments")}


def code(p, table, onset):
    old, new, text = CODE[table]
    p.commit_at(onset - timedelta(minutes=p.rng.randint(15, 90)), f"sql/{table}.sql", old, new, p.rng.choice([f"{table}: simplify", f"{table}: clean up query", f"small refactoring in {table}"]), p.rng.choice(PEOPLE))
    return text


def limit(p, task, onset):
    text = (TEMPLATE / "config/jobs.yaml").read_text(encoding="utf-8")
    start = text.index(task + ":\n")
    block = text[start:text.index("timeout_seconds: ", start) + len("timeout_seconds: ")]
    old, new = yaml.safe_load(text)[task]["timeout_seconds"], p.rng.randint(5, 10)
    p.commit_at(onset - timedelta(minutes=p.rng.randint(15, 90)), "config/jobs.yaml", f"{block}{old}\n", f"{block}{new}\n", p.rng.choice(["tune job limits", "config cleanup", "review timeouts"]), p.rng.choice(PEOPLE))
    return f"The time limit of {task} was cut from {old} to {new} seconds"


ACCESS = {"export_tracking_portal": ("sa-export", "marts.mart_hub_sla"), "fct_revenue": ("sa-transform", "raw.raw_rates"), "stg_scans": ("sa-transform", "raw.raw_scans")}


def access(p, task, onset):
    who, table = ACCESS[task]
    when = onset - timedelta(minutes=p.rng.randint(10, 80))
    p.audit_event(when, f"{p.rng.choice(PEOPLE)[1]}@parcel.example", "SetIamPolicy", "parcel-prod/tables/" + table,
                  {"action": "REMOVE", "role": "roles/bigquery.dataViewer", "member": f"serviceAccount:{who}@parcel-prod"})
    _fail(p, [task], when, f"403 Access Denied: Table parcel-prod:{table}: User does not have bigquery.tables.getData permission")
    return f"The account {who} lost its right to read {table.split('.')[1]}"


def password(p, system, onset):
    when = onset - timedelta(minutes=p.rng.randint(10, 80))
    stamp = when.strftime("%Y-%m-%d %H:%M:%S")
    if system == "partner-api":
        p.audit_event(when - timedelta(days=90), "terraform@parcel.example", "iam.serviceAccountKeys.create", "sa-partner", {"key_id": f"k-{p.rng.randint(1000, 9999)}", "validBeforeTime": stamp})
        _fail(p, ["ingest_rates", "ingest_customs"], when, "HTTP 401 Unauthorized from partner-api: invalid_grant")
        return "The key for the partner company expired"
    p.audit_event(when - timedelta(days=60), "terraform@parcel.example", "cloudsql.users.update", "shipments-db/users/ingest", {"passwordValidUntil": stamp})
    _fail(p, ["ingest_shipments"], when, "FATAL: password authentication failed for user \"ingest\"")
    return "The password of the shipments database expired"


def outage(p, system, onset):
    when = onset - timedelta(minutes=5)
    tasks, text = {"cloud-storage": ([f"ingest_scans_{h.lower()}" for h in HUBS], "503 Service Unavailable: storage.googleapis.com asia-south1 backendError"),
                   "partner-api": (["ingest_rates", "ingest_customs"], "HTTP 503 Service Unavailable from partner-api"),
                   "shipments-db": (["ingest_shipments"], "could not connect to server: the database system is shutting down")}[system]
    p.metric_boost = {system: (when, p.end + STEP)}
    _fail(p, tasks, when, text)
    return f"{system} went down"


def pause(p, _, onset):
    p.paused_from = onset
    p.audit_event(onset - timedelta(minutes=p.rng.randint(10, 90)), f"{p.rng.choice(PEOPLE)[1]}@parcel.example", "composer.dags.patch", "dags/parcel_pipeline", {"before": {"is_paused": False}, "after": {"is_paused": True}})
    return "Somebody paused the whole pipeline"


def nothing(p, kind, onset):
    if kind in ("mart_revenue", "mart_hub_sla"):
        p.commit_at(p.end - timedelta(minutes=p.rng.randint(40, 110)), "monitoring/freshness.yaml", f"{kind}:\n  max_age_minutes: 300", f"{kind}:\n  max_age_minutes: 20", "stricter freshness check", p.rng.choice(PEOPLE))
        return f"Nothing is broken. Only the alarm rule of {kind} is too strict: 20 minutes instead of 300"

    def once(ctx):
        if ctx["now"] == p.end and ctx["attempt"] == 1:
            raise TaskError("HTTP 502 Bad Gateway from partner-api")
    p.hooks[kind] = once
    return f"Nothing is broken. {kind} failed one time and worked on the second try"


BREAKS = {
    "ids": (ids, "Mix up the ids", "A hub changes how it writes shipment ids", "Which hub?", HUB_LIST),
    "twice": (twice, "Send scans twice", "A hub sends every scan two times", "Which hub?", HUB_LIST),
    "lost": (lost, "Lose scans", "Most scans of a hub never arrive", "Which hub?", HUB_LIST),
    "clock": (clock, "Set a wrong clock", "The scanners of a hub show the wrong time", "Which hub?", HUB_LIST),
    "grams": (grams, "Mix up kg and grams", "A hub sends its weights in grams", "Which hub?", [(h, c, "ingest_shipments") for h, c, _ in HUB_LIST]),
    "price": (price, "Send wrong prices", "The partner company sends a wrong price", "Which service?", [(s, s.capitalize(), "ingest_rates") for s in ("express", "standard", "freight")]),
    "code": (code, "Make a bad code change", "Somebody edits a query and gets it wrong", "Which table?",
             [("fct_revenue", "Price per shipment", "fct_revenue"), ("stg_scans", "Cleaned scans", "stg_scans"), ("mart_hub_sla", "Hub performance", "mart_hub_sla"), ("mart_revenue", "Revenue", "mart_revenue")]),
    "limit": (limit, "Cut a time limit", "A job gets far too little time", "Which job?",
              [("fct_shipment_events", "Scans with shipments", "fct_shipment_events"), ("fct_revenue", "Price per shipment", "fct_revenue"), ("ingest_shipments", "Shipments import", "ingest_shipments"), ("ingest_rates", "Price list import", "ingest_rates")]),
    "access": (access, "Take away access", "A job is no longer allowed to read its data", "Which job?",
               [("stg_scans", "Cleaned scans", "stg_scans"), ("fct_revenue", "Price per shipment", "fct_revenue"), ("export_tracking_portal", "Tracking website", "export_tracking_portal")]),
    "password": (password, "Let a password expire", "A login stops working", "For what?", [("partner-api", "Partner company", "partner-api"), ("shipments-db", "Shipments database", "shipments-db")]),
    "outage": (outage, "Switch off a service", "An outside service goes down", "Which one?",
               [("cloud-storage", "File storage", "cloud-storage"), ("partner-api", "Partner company", "partner-api"), ("shipments-db", "Shipments database", "shipments-db")]),
    "pause": (pause, "Pause everything", "Somebody stops the whole pipeline", None, [("all", "The whole pipeline", None)]),
    "nothing": (nothing, "Send a false alarm", "Nothing is broken, but an alarm rings", "Which alarm?",
                [("mart_revenue", "Revenue is late", "mart_revenue"), ("mart_hub_sla", "Hub table is late", "mart_hub_sla"), ("ingest_customs", "Customs import error", "ingest_customs")]),
}


def menu():
    """What the screen offers."""
    return [{"id": k, "title": t, "text": x, "ask": ask, "where": [{"id": i, "label": n, "station": s} for i, n, s in places]}
            for k, (_, t, x, ask, places) in BREAKS.items()]


def choose(what, where, rng=random):
    """Check the choice. "surprise" picks one at random."""
    if what == "surprise":
        what = rng.choice(list(BREAKS))
        where = rng.choice(BREAKS[what][4])[0]
    if what not in BREAKS or where not in [w[0] for w in BREAKS[what][4]]:
        raise ValueError("This choice does not exist.")
    return what, where


def apply(p, what, where):
    """Break the running platform. It takes effect with the run at p.end. Returns what was broken, for the person only."""
    fn, title, _, _, places = BREAKS[what]
    text = fn(p, where, p.end)
    place = next(w for w in places if w[0] == where)
    return {"what": title, "text": text, "where": place[1], "station": place[2], "since": None if what == "nothing" else f"{p.end:%d %b %H:%M}"}
