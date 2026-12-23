"""A small parcel data platform that we can break on purpose.

Every run really executes the SQL files of the repo in DuckDB, so when a fault is
injected the bad numbers come out of the pipeline itself.
Google Cloud services are emulated: only the log format is copied from Cloud Logging.
"""
import json
import os
import random
import re
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

import duckdb
import yaml

TEMPLATE = Path(__file__).parent / "repo_template"
HUBS = ["BLR", "DEL", "BOM", "MAA", "HYD"]
SERVICES = {"EXPRESS": 95.0, "STANDARD": 48.0, "FREIGHT": 31.0}
DAYS = 16
STEP = timedelta(hours=4)

ACCOUNT = {"ingest_shipments": "sa-ingest", "ingest_rates": "sa-partner",
           "ingest_customs": "sa-partner", "export_tracking_portal": "sa-export"}
SQL_TASKS = {
    "stg_scans": [f"ingest_scans_{h.lower()}" for h in HUBS],
    "stg_shipments": ["ingest_shipments"],
    "fct_shipment_events": ["stg_scans", "stg_shipments"],
    "fct_revenue": ["stg_shipments", "ingest_rates"],
    "mart_hub_sla": ["fct_shipment_events"],
    "mart_revenue": ["fct_revenue"],
}


class TaskError(Exception):
    pass


class Platform:
    def __init__(self, seed, end, workdir):
        self.rng = random.Random(seed)
        self.end = end                      # time of the last run
        self.repo = Path(workdir) / "repo"
        self.db = duckdb.connect()
        self.logs, self.runs, self.audit, self.metrics = [], [], [], []
        self.pending = []                   # commits waiting for their time
        self.hooks = {}                     # task name -> function(ctx), used by faults
        self.metric_boost = {}
        self.paused_from = None
        self.next_id = 7410000
        self.recent = []
        self._setup_repo()
        self._setup_db()

    # ---------- repo ----------
    def _git(self, *args, when=None, who=("Asha Pillai", "asha")):
        env = dict(os.environ)
        if when:
            stamp = when.strftime("%Y-%m-%dT%H:%M:%S+0000")
            env.update(GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
        subprocess.run(["git", "-c", f"user.name={who[0]}", "-c", f"user.email={who[1]}@parcel.example",
                        "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false",
                        "-C", str(self.repo), *args],
                       check=True, capture_output=True, env=env)

    def _setup_repo(self):
        shutil.copytree(TEMPLATE, self.repo)
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.repo)], check=True, capture_output=True)
        self._git("add", "-A")
        self._git("commit", "-q", "-m", "initial platform import", when=self.end - timedelta(days=DAYS + 20))

    def commit_at(self, when, path, old, new, message, who=("Asha Pillai", "asha")):
        """Queue an edit. It takes effect at `when`, like a normal deploy."""
        self.pending.append((when, path, old, new, message, who))

    def _apply_commits(self, now):
        for item in sorted(self.pending, key=lambda c: c[0]):
            when, path, old, new, message, who = item
            if when > now:
                continue
            f = self.repo / path
            text = f.read_text(encoding="utf-8")
            if old and old not in text:
                raise ValueError(f"{path}: text to replace not found")
            f.write_text(text.replace(old, new, 1) if old else text + new, encoding="utf-8", newline="\n")
            self._git("add", "-A")
            self._git("commit", "-q", "-m", message, when=when, who=who)
            self.log(when + timedelta(minutes=2), "cloud-build", "INFO", f"Deployed parcel-platform: {message}")
            self.pending.remove(item)

    # ---------- helpers ----------
    def _setup_db(self):
        self.db.execute("""
        CREATE TABLE raw_scans(scan_id BIGINT, shipment_id VARCHAR, hub VARCHAR, status VARCHAR,
                               scanned_at TIMESTAMP, feed VARCHAR, run_id VARCHAR);
        CREATE TABLE raw_shipments(shipment_id VARCHAR, hub VARCHAR, service VARCHAR, weight_kg DOUBLE,
                               consignee_email VARCHAR, consignee_phone VARCHAR, booked_at TIMESTAMP, run_id VARCHAR);
        CREATE TABLE raw_rates(service VARCHAR, zone VARCHAR, inr_per_kg DOUBLE, run_id VARCHAR);
        CREATE TABLE raw_customs(shipment_id VARCHAR, cleared BOOLEAN, run_id VARCHAR);
        CREATE TABLE stg_scans(scan_id BIGINT, shipment_id VARCHAR, hub VARCHAR, status VARCHAR,
                               scanned_at TIMESTAMP, feed VARCHAR, run_id VARCHAR);
        CREATE TABLE stg_shipments(shipment_id VARCHAR, hub VARCHAR, service VARCHAR, weight_kg DOUBLE,
                               booked_at TIMESTAMP, run_id VARCHAR);
        CREATE TABLE fct_shipment_events(scan_id BIGINT, shipment_id VARCHAR, hub VARCHAR, status VARCHAR,
                               scanned_at TIMESTAMP, service VARCHAR, run_id VARCHAR);
        CREATE TABLE fct_revenue(shipment_id VARCHAR, hub VARCHAR, service VARCHAR, weight_kg DOUBLE,
                               revenue_inr DOUBLE, run_id VARCHAR);
        CREATE TABLE mart_hub_sla(run_id VARCHAR, hub VARCHAR, scan_events BIGINT, shipments_tracked BIGINT);
        CREATE TABLE mart_revenue(run_id VARCHAR, hub VARCHAR, billed_shipments BIGINT, revenue_inr DOUBLE);
        """)
        self.db.execute("CREATE VIEW raw_shipments_index AS " + (self.repo / "sql/raw_shipments_index.sql").read_text())

    def _insert(self, table, rows):
        for i in range(0, len(rows), 200):          # one big INSERT is much faster than executemany
            part = [list(r) for r in rows[i:i + 200]]
            marks = ",".join("(" + ",".join("?" * len(r)) + ")" for r in part)
            self.db.execute(f"INSERT INTO {table} VALUES {marks}", [v for r in part for v in r])

    def log(self, ts, component, severity, text, run_id=None, project="parcel-prod"):
        labels = {"task_id": component}
        if run_id:
            labels["run_id"] = run_id
        self.logs.append({"timestamp": ts.strftime("%Y-%m-%dT%H:%M:%SZ"), "severity": severity,
                          "resource": {"type": "cloud_composer_environment",
                                       "labels": {"project_id": project, "location": "asia-south1"}},
                          "labels": labels, "textPayload": text})

    def audit_event(self, ts, who, method, resource, detail):
        self.audit.append({"event_time": ts.strftime("%Y-%m-%d %H:%M:%S"), "principal": who,
                           "method": method, "resource": resource, "detail": json.dumps(detail)})

    # ---------- one run ----------
    def run_all(self):
        now = self.end - timedelta(days=DAYS) + STEP
        while now <= self.end:
            self._apply_commits(now)
            if not self.paused_from or now < self.paused_from:
                self._run_once(now)
            now += STEP

    def _volume(self, now):
        window = now - timedelta(hours=2)
        factor = 0.35 if window.weekday() == 6 else 1.0
        return factor * (0.55 if window.hour < 6 else 1.0)

    def _run_once(self, now):
        run_id = now.strftime("run_%Y%m%d_%H%M")
        state, clock = {}, now + timedelta(seconds=20)
        cfg = yaml.safe_load((self.repo / "config/jobs.yaml").read_text())
        volume = self._volume(now)

        ingest = [("ingest_shipments", self._ingest_shipments)]
        ingest += [(f"ingest_scans_{h.lower()}", self._ingest_scans) for h in HUBS]
        ingest += [("ingest_rates", self._ingest_rates), ("ingest_customs", self._ingest_customs)]
        for task, fn in ingest:
            state[task] = self._attempt(task, fn, run_id, now, clock, self.rng.randint(25, 70), volume, cfg)
            clock += timedelta(seconds=15)
        clock += timedelta(minutes=3)

        for task, parents in SQL_TASKS.items():
            slow = task == "fct_shipment_events"
            seconds = self.rng.randint(140, 190) if slow else self.rng.randint(12, 45)
            if any(state[p] != "success" for p in parents):
                state[task] = "upstream_failed"
                self._record(run_id, task, clock, clock, "upstream_failed", 0, 0)
                self.log(clock, task, "WARNING", "Skipped: upstream task did not succeed", run_id)
                continue
            state[task] = self._attempt(task, self._run_sql, run_id, now, clock, seconds, volume, cfg)
            clock += timedelta(seconds=seconds + 5)

        if state["mart_hub_sla"] == "success":
            self._attempt("export_tracking_portal", self._export, run_id, now, clock, 40, volume, cfg)
        else:
            self._record(run_id, "export_tracking_portal", clock, clock, "upstream_failed", 0, 0)
        self._sample_metrics(now)

    def _attempt(self, task, fn, run_id, now, clock, seconds, volume, cfg):
        job = cfg.get("ingest_scans" if task.startswith("ingest_scans") else task, {})
        limit = job.get("timeout_seconds", 900)
        for attempt in (1, 2, 3):
            start = clock + timedelta(minutes=5 * (attempt - 1))
            ctx = dict(task=task, run_id=run_id, now=now, start=start, volume=volume, attempt=attempt, cfg=job)
            stop = start + timedelta(seconds=min(seconds, limit))
            self.log(start, task, "INFO", f"Starting attempt {attempt} of 3", run_id)
            try:
                if seconds > limit:
                    raise TaskError(f"Task exceeded its deadline and was terminated after {limit}s")
                if task in self.hooks:
                    self.hooks[task](ctx)
                rows = fn(ctx)
            except (TaskError, duckdb.Error) as e:
                self.log(stop, task, "ERROR", f"Attempt {attempt} failed: {e}", run_id)
                self._record(run_id, task, start, stop, "failed", 0, attempt)
                continue
            self.log(stop, task, "INFO", f"Finished, rows_written={rows}", run_id)
            self._record(run_id, task, start, stop, "success", rows, attempt)
            return "success"
        return "failed"

    def _record(self, run_id, task, start, stop, state, rows, attempt):
        account = "sa-ingest" if task.startswith("ingest_scans") else ACCOUNT.get(task, "sa-transform")
        self.runs.append((run_id, task, account, start, stop, state, rows, attempt))

    def _sample_metrics(self, now):
        for svc, rate in {"cloud-storage": 0.002, "partner-api": 0.004, "shipments-db": 0.001, "bigquery": 0.001}.items():
            value, latency = rate * self.rng.uniform(0.5, 1.6), self.rng.uniform(80, 160)
            window = self.metric_boost.get(svc)
            if window and window[0] <= now <= window[1]:
                value, latency = self.rng.uniform(0.35, 0.6), self.rng.uniform(2200, 5200)
            self.metrics.append((now, svc, "asia-south1", round(value, 4), round(latency, 1)))

    # ---------- tasks ----------
    def _ingest_shipments(self, ctx):
        rows = []
        for _ in range(int(self.rng.randint(110, 135) * ctx["volume"])):
            self.next_id += self.rng.randint(1, 3)
            sid = str(self.next_id)
            name = self.rng.choice(["ravi", "neha", "imran", "divya", "arjun", "sneha"])
            rows.append([sid, self.rng.choice(HUBS), self.rng.choice(list(SERVICES)),
                         round(self.rng.uniform(0.3, 24), 2), f"{name}{sid[-3:]}@mail.example",
                         f"+9198{self.rng.randint(10000000, 99999999)}",
                         ctx["now"] - timedelta(minutes=self.rng.randint(1, 239))])
            self.recent.append(sid)
        self.recent = self.recent[-400:]
        rows = self.transform_shipments(rows, ctx)
        self._insert("raw_shipments", [r + [ctx["run_id"]] for r in rows])
        return len(rows)

    def transform_shipments(self, rows, ctx):   # replaced by some faults
        return rows

    def _ingest_scans(self, ctx):
        hub = ctx["task"][-3:].upper()
        rows = []
        for _ in range(int(self.rng.randint(34, 46) * ctx["volume"])):
            status = self.rng.choices(["ARRIVED", "DEPARTED", "OUT_FOR_DELIVERY", None, "TEST"], [34, 26, 14, 24, 2])[0]
            rows.append([self.rng.randint(10**9, 10**10), self.rng.choice(self.recent), hub, status,
                         ctx["now"] - timedelta(minutes=self.rng.randint(1, 239)), hub.lower()])
        rows = self.transform_scans(rows, ctx)
        self._insert("raw_scans", [r + [ctx["run_id"]] for r in rows])
        return len(rows)

    def transform_scans(self, rows, ctx):       # replaced by some faults
        return rows

    def _partner_call(self, ctx, resource, total):
        size = ctx["cfg"]["page_size"]
        pages = -(-total // size)
        self.log(ctx["start"] + timedelta(seconds=3), ctx["task"], "INFO",
                 f"GET /v2/{resource} total_rows={total} size={size} pages={pages}", ctx["run_id"])
        if pages > 60:
            raise TaskError(f"HTTP 429 Too Many Requests from partner-api on page 61 of {pages} (X-RateLimit-Limit: 60/min)")

    def _ingest_rates(self, ctx):
        self._partner_call(ctx, "rates", 4200)
        rows = [[s, h, round(p * (1 + 0.03 * i), 2), ctx["run_id"]] for s, p in SERVICES.items() for i, h in enumerate(HUBS)]
        rows = self.transform_rates(rows, ctx)
        self._insert("raw_rates", rows)
        return len(rows)

    def transform_rates(self, rows, ctx):       # replaced by some faults
        return rows

    def _ingest_customs(self, ctx):
        self._partner_call(ctx, "customs", 1800)
        rows = [[s, self.rng.random() < 0.9, ctx["run_id"]] for s in self.rng.sample(self.recent, min(12, len(self.recent)))]
        self._insert("raw_customs", rows)
        return len(rows)

    def _run_sql(self, ctx):
        table = ctx["task"]
        sql = (self.repo / "sql" / f"{table}.sql").read_text()
        sql = re.sub(r"\{\{\s*run_id\s*\}\}", ctx["run_id"], sql)
        before = self.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        self.db.execute(f"INSERT INTO {table} {sql}")
        return self.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] - before

    def _export(self, ctx):
        return self.db.execute("SELECT count(*) FROM mart_hub_sla WHERE run_id = ?", [ctx["run_id"]]).fetchone()[0]

    # ---------- save as an incident folder ----------
    def save(self, out, signal, drop=()):
        out = Path(out)
        if out.exists():
            shutil.rmtree(out)
        (out / "data").mkdir(parents=True)
        self.db.execute("CREATE TABLE job_runs(run_id VARCHAR, task VARCHAR, service_account VARCHAR, started_at TIMESTAMP,"
                        " ended_at TIMESTAMP, state VARCHAR, rows_written BIGINT, attempt INT)")
        self._insert("job_runs", self.runs)
        self.db.execute("CREATE TABLE service_metrics(ts TIMESTAMP, service VARCHAR, region VARCHAR,"
                        " error_rate DOUBLE, p95_latency_ms DOUBLE)")
        self._insert("service_metrics", self.metrics)
        tables = self.db.execute("SELECT table_name FROM information_schema.tables WHERE table_type = 'BASE TABLE'").fetchall()
        for (t,) in tables:
            self.db.execute(f"COPY {t} TO '{(out / 'data' / (t + '.parquet')).as_posix()}' (FORMAT parquet)")
        if "logs" not in drop:
            (out / "logs").mkdir()
            self.logs.sort(key=lambda r: r["timestamp"])
            with open(out / "logs/composer.jsonl", "w", newline="\n") as f:
                f.writelines(json.dumps(r) + "\n" for r in self.logs)
        if "audit" not in drop:
            self.audit.sort(key=lambda r: r["event_time"])
            (out / "data/audit_events.json").write_text(json.dumps(self.audit, indent=1), newline="\n")
        if "repo" not in drop:
            # one file instead of a nested .git folder, so incidents can be committed
            self._git("bundle", "create", str((out / "repo.bundle").resolve()), "HEAD", "main")
        shutil.copy(TEMPLATE.parent / "past_incidents.json", out / "data/past_incidents.json")
        (out / "signal.json").write_text(json.dumps(signal, indent=2), newline="\n")
