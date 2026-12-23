"""Loads an incident folder into a private in-memory copy.

The folder can hold any mix of logs, tables, SQL, code, config and a git repo (or a git bundle).
Nothing here knows about a particular incident. The original files are only ever read.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import duckdb
import sqlglot
from sqlglot import exp

TEXT = {".sql", ".py", ".yaml", ".yml", ".json", ".md", ".txt", ".log", ".toml", ".ini", ".cfg", ".tf", ".java",
        ".scala", ".sh", ".xml", ".csv", ".jsonl", ".ndjson", ".conf", ".properties", ".js", ".ts", ".go"}
TIME_KEYS = ("timestamp", "time", "ts", "@timestamp", "event_time", "datetime", "receiveTimestamp")
TEXT_KEYS = ("textPayload", "message", "msg", "jsonPayload", "protoPayload", "log", "error")
STAMP = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d)?")
LEVEL = re.compile(r"\b(DEBUG|INFO|NOTICE|WARN(?:ING)?|ERROR|CRITICAL|FATAL)\b")


class NotAllowed(ValueError):
    """The agent asked for something that is not read-only. These attempts are counted and shown."""


def fingerprint(folder):
    """One hash for the whole folder. Taken before and after, to show we changed nothing."""
    h = hashlib.sha256()
    for f in sorted(p for p in Path(folder).rglob("*") if p.is_file()):
        h.update(f.relative_to(folder).as_posix().encode() + b"\0" + f.read_bytes())
    return h.hexdigest()


def _name(text):
    return re.sub(r"\W+", "_", text).strip("_").lower() or "t"


def _clean_time(value):
    m = STAMP.search(str(value))
    return m.group(0).replace("T", " ") if m else None


class Workspace:
    def __init__(self, folder, signal=None):
        self.folder = Path(folder).resolve()
        if not self.folder.is_dir():
            raise FileNotFoundError(f"no such incident folder: {folder}")
        self.before = fingerprint(self.folder)
        self.tmp = Path(tempfile.mkdtemp(prefix="pramana_"))
        self.db = duckdb.connect()
        self.db.execute("SET TimeZone='UTC'")
        self.repos = {}
        self.notes = []            # anything we could not load, shown to the agent
        self.alerts = self._load_alerts(signal)        # one or more, each with an id A1, A2...
        self.signal = self.alerts[0]
        self._load_repos()
        self._load_logs_and_tables()
        self._load_commits()
        self.lineage = self._build_lineage()
        # from here on SQL cannot touch files or the network
        self.db.execute("SET enable_external_access=false")
        self.db.execute("SET lock_configuration=true")

    def close(self):
        self.db.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def untouched(self):
        return fingerprint(self.folder) == self.before

    # ---------- loading ----------
    def _load_alerts(self, given):
        """The abnormal signal: JSON (one alert, a list, or {"alerts": [...]}), plain text, or passed in by the caller."""
        found = []
        for text in [given] if given else self._signal_texts():
            if isinstance(text, str):
                try:
                    text = json.loads(text)
                except ValueError:
                    text = {"message": text.strip()[:4000]}
            many = text.get("alerts") if isinstance(text, dict) and isinstance(text.get("alerts"), list) else text if isinstance(text, list) else [text]
            found += [dict(a) if isinstance(a, dict) else {"message": str(a)} for a in many]
        found = found[:40] or [{"message": "No signal file was given. Look for anything abnormal in the data and logs."}]
        for i, a in enumerate(found, 1):
            a["alert"] = f"A{i}"
            a.setdefault("message", json.dumps({k: v for k, v in a.items() if k != "alert"})[:1000])
        return found

    def _signal_texts(self):
        files = []
        for pattern in ("signal*", "alert*", "ticket*"):
            files += [f for f in sorted(self.folder.glob(pattern)) if f.is_file() and f not in files]
        return [f.read_text(encoding="utf-8", errors="replace") for f in files]

    def _load_repos(self):
        for b in sorted(self.folder.rglob("*.bundle")):
            target = self.tmp / b.stem
            r = subprocess.run(["git", "-c", "core.autocrlf=false", "clone", "-q", str(b), str(target)], capture_output=True, text=True)
            if r.returncode == 0:
                self.repos[b.stem] = target
                if self.git(b.stem, "log", "-1").startswith("git error"):       # bundle made without HEAD
                    branch = self.git(b.stem, "branch", "-r", "--format=%(refname:short)").split()
                    if branch:
                        self.git(b.stem, "checkout", "-q", "--detach", branch[0])
            else:
                self.notes.append(f"could not open {b.name}: {r.stderr.strip()[:200]}")
        for g in sorted(self.folder.rglob(".git")):
            if g.is_dir():
                target = self.tmp / (g.parent.name if g.parent != self.folder else "repo")
                shutil.copytree(g.parent, target, dirs_exist_ok=True)     # work on a copy
                self.repos[target.name] = target

    def files(self):
        """Every readable file as (shown name, real path)."""
        out = []
        inside_repo = [g.parent for g in self.folder.rglob(".git")]
        for f in sorted(self.folder.rglob("*")):
            if f.is_file() and ".git" not in f.parts and not any(r in f.parents for r in inside_repo):
                out.append((f.relative_to(self.folder).as_posix(), f))
        for name, root in self.repos.items():
            for f in sorted(root.rglob("*")):
                if f.is_file() and ".git" not in f.relative_to(root).parts:
                    out.append((f"{name}/{f.relative_to(root).as_posix()}", f))
        return out

    def _load_logs_and_tables(self):
        self.db.execute("CREATE TABLE logs(file VARCHAR, line INT, ts TIMESTAMP, severity VARCHAR,"
                        " component VARCHAR, message VARCHAR, raw VARCHAR)")
        for name, f in self.files():
            if any(name.startswith(r + "/") for r in self.repos) or name.lower().startswith(("signal", "alert", "ticket")):
                continue
            ext = f.suffix.lower()
            try:
                if ext in (".jsonl", ".ndjson", ".log", ".txt", ".out"):
                    self._load_log(name, f)
                elif ext in (".parquet", ".csv", ".tsv", ".json"):
                    self._load_table(f, ext)
                elif ext in (".duckdb", ".db", ".sqlite"):
                    self._load_database(f)
            except Exception as e:                      # one bad file should not stop an investigation
                self.notes.append(f"could not load {name}: {str(e)[:200]}")

    def _free_name(self, base):
        taken = {t for (t,) in self.db.execute("SELECT table_name FROM information_schema.tables").fetchall()}
        name, i = base, 2
        while name in taken:
            name, i = f"{base}_{i}", i + 1
        return name

    def _load_table(self, f, ext):
        reader = {".parquet": "read_parquet", ".json": "read_json_auto"}.get(ext, "read_csv_auto")
        path = f.as_posix().replace("'", "''")
        self.db.execute(f'CREATE TABLE "{self._free_name(_name(f.stem))}" AS SELECT * FROM {reader}(\'{path}\')')

    def _load_database(self, f):
        kind = "" if f.read_bytes()[8:12] == b"DUCK" else ", TYPE sqlite"
        self.db.execute(f"ATTACH '{f.as_posix()}' AS src (READ_ONLY{kind})")
        rows = self.db.execute("SELECT table_schema, table_name FROM information_schema.tables WHERE table_catalog = 'src'").fetchall()
        for schema, table in rows:
            self.db.execute(f'CREATE TABLE "{self._free_name(_name(table))}" AS SELECT * FROM src."{schema}"."{table}"')
        self.db.execute("DETACH src")

    def _load_log(self, name, f):
        rows = []
        for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except ValueError:
                d = None
            if isinstance(d, dict):
                rows.append([name, i, *self._parse_json_log(d), line])
            else:
                level = LEVEL.search(line)
                rows.append([name, i, _clean_time(line), level.group(1) if level else None, None, line, line])
        if rows:
            self.db.executemany("INSERT INTO logs VALUES (?,?,?,?,?,?,?)", rows)

    @staticmethod
    def _parse_json_log(d):
        ts = next((_clean_time(d[k]) for k in TIME_KEYS if d.get(k)), None)
        body = next((d[k] for k in TEXT_KEYS if d.get(k)), "")
        if isinstance(body, dict):
            body = body.get("message") or json.dumps(body)
        labels = d.get("labels") if isinstance(d.get("labels"), dict) else {}
        resource = d.get("resource") if isinstance(d.get("resource"), dict) else {}
        where = {**(resource.get("labels") or {}), **labels, **d}
        component = next((str(where[k]) for k in ("task_id", "job_name", "job", "service_name", "service", "component",
                                                  "module_id", "logger", "logName") if where.get(k)), None)
        return ts, d.get("severity") or d.get("level"), component, str(body)

    def _load_commits(self):
        self.db.execute("CREATE TABLE git_commits(repo VARCHAR, hash VARCHAR, ts TIMESTAMP, author VARCHAR, subject VARCHAR, files VARCHAR)")
        for name, root in self.repos.items():
            out = self.git(name, "log", "--name-only", "--date=format-local:%Y-%m-%d %H:%M:%S", "--pretty=format:%x1e%h%x1f%cd%x1f%an%x1f%s")
            for block in out.split("\x1e")[1:]:
                head, *files = block.strip().splitlines()
                h, ts, who, subject = head.split("\x1f")
                self.db.execute("INSERT INTO git_commits VALUES (?,?,?,?,?,?)", [name, h, ts, who, subject, ", ".join(x for x in files if x)])

    def git(self, repo, *args):
        r = subprocess.run(["git", "--no-pager", "-C", str(self.repos[repo]), *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env={**os.environ, "TZ": "UTC0"})
        return r.stdout if r.returncode == 0 else "git error: " + r.stderr.strip()

    # ---------- lineage ----------
    def _build_lineage(self):
        """source -> target edges, read from the SQL files and any lineage file."""
        edges = set()
        for name, f in self.files():
            if f.suffix.lower() == ".sql":
                text = re.sub(r"\{\{\s*(?:ref|source)\(([^)]*)\)\s*\}\}",
                              lambda m: re.findall(r"['\"]([^'\"]+)['\"]", m.group(1))[-1], f.read_text(errors="replace"))
                text = re.sub(r"\{\{.*?\}\}|\{%.*?%\}", "x", text, flags=re.S)
                try:
                    statements = sqlglot.parse(text, read="bigquery")
                except Exception:
                    self.notes.append(f"could not parse {name} for lineage")
                    continue
                for s in (s for s in statements if s):
                    target = f.stem
                    if isinstance(s, (exp.Create, exp.Insert, exp.Merge)) and s.this.find(exp.Table):
                        target = s.this.find(exp.Table).name
                    ctes = {c.alias for c in s.find_all(exp.CTE)}
                    edges |= {(t.name.lower(), target.lower()) for t in s.find_all(exp.Table)
                              if t.name and t.name not in ctes and t.name.lower() != target.lower()}
            elif "lineage" in f.name.lower() and f.suffix == ".json":
                try:
                    for e in json.loads(f.read_text()).get("edges", []):
                        a, b = (e["source"], e["target"]) if isinstance(e, dict) else e
                        edges.add((str(a).lower(), str(b).lower()))
                except Exception:
                    self.notes.append(f"could not read {name}")
        return edges

    def reach(self, start, forward=True):
        seen, todo = set(), [start.lower()]
        while todo:
            node = todo.pop()
            for a, b in self.lineage:
                nxt = b if forward and a == node else a if not forward and b == node else None
                if nxt and nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        return seen

    # ---------- SQL ----------
    def check_select(self, sql):
        """Only one plain SELECT is allowed."""
        parsed = [s for s in sqlglot.parse(sql, read="duckdb") if s]
        if len(parsed) != 1 or not isinstance(parsed[0], (exp.Query, exp.Describe, exp.Summarize)):
            raise NotAllowed("only a single SELECT is allowed")
        if any(parsed[0].find(k) for k in (exp.Insert, exp.Update, exp.Delete, exp.Create, exp.Drop, exp.Command)):
            raise NotAllowed("only a single SELECT is allowed")
        return parsed[0]

    def select(self, sql, limit=60):
        self.check_select(sql)
        cur = self.db.execute(sql)
        cols = [c[0] for c in cur.description]
        rows = cur.fetchmany(limit + 1)
        return cols, rows[:limit], len(rows) > limit

    def scalar(self, sql, setup=()):
        """First value of a query. `setup` statements make a what-if version of the
        tables; everything is rolled back afterwards, and it is only our copy anyway."""
        self.check_select(sql)
        self.db.execute("BEGIN")
        try:
            for s in setup:
                for stmt in (x for x in sqlglot.parse(s, read="duckdb") if x):
                    if not isinstance(stmt, (exp.Create, exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Alter)):
                        raise NotAllowed(f"not allowed in setup: {s[:80]}")
                self.db.execute(s)
            row = self.db.execute(sql).fetchone()
            return row[0] if row else None
        finally:
            self.db.execute("ROLLBACK")

    def sources(self):
        """Which kinds of evidence exist in this incident, and which do not."""
        count = lambda t: self.db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        names = {t for t, _, _ in self.tables()}
        suffixes = {f.suffix.lower() for _, f in self.files()}
        columns = {c.lower() for _, _, cols in self.tables() for c, _ in cols}
        found = {
            "logs": count("logs") > 0,
            "change history (git)": count("git_commits") > 0,
            "code or SQL files": bool(suffixes & {".sql", ".py", ".java", ".scala", ".go", ".ts", ".js"}),
            "configuration files": bool(suffixes & {".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".properties", ".tf"}),
            "source data and tables": bool(names - {"logs", "git_commits", "past_incidents"}),
            "job execution history": bool({"state", "attempt"} & columns and {"task", "job", "job_name", "task_id", "dag_id"} & columns),
            "audit events": any("audit" in t for t in names),
            "metrics": any("metric" in t for t in names),
            "past incidents": any("past_incident" in t for t in names),
        }
        return [k for k, ok in found.items() if ok], [k for k, ok in found.items() if not ok]

    def tables(self):
        out = []
        for (t,) in self.db.execute("SELECT table_name FROM information_schema.tables ORDER BY 1").fetchall():
            cols = self.db.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_name = ? ORDER BY ordinal_position", [t]).fetchall()
            n = self.db.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
            out.append((t, n, cols))
        return out
