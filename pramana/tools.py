"""The only things the agent can do. All of them read, none of them write."""
import re

import duckdb

from pramana.workspace import NotAllowed

LIMIT = 4500        # characters of one result shown to the model


def _table(cols, rows, more):
    if not rows:
        return "(no rows)"
    lines = [" | ".join(cols)] + [" | ".join("NULL" if v is None else str(v)[:300] for v in r) for r in rows]
    return "\n".join(lines) + ("\n... more rows, use a filter or aggregate" if more else "")


class Tools:
    def __init__(self, workspace, evidence, ledger):
        self.ws, self.evidence, self.ledger = workspace, evidence, ledger
        self.blocked = []           # requests that were refused because they do not only read
        self.names = {"sql": self.sql, "read_file": self.read_file, "search": self.search,
                      "git_show": self.git_show, "lineage": self.lineage}

    def run(self, name, args):
        """Returns (evidence id or None, text). Errors go back to the model as text."""
        if name not in self.names:
            self.blocked.append(f"{name}: no such tool")
            return None, f"unknown tool {name}. Tools: {', '.join(self.names)}, open_suspect, predict, conclude"
        try:
            text = self.names[name](**args)
        except TypeError as e:
            return None, f"wrong arguments for {name}: {e}"
        except Exception as e:
            if isinstance(e, (NotAllowed, duckdb.PermissionException)):
                self.blocked.append(f"{name}: {str(e)[:200]}")
            return None, f"{name} failed: {str(e)[:500]}"
        if len(text) > LIMIT:
            text = text[:LIMIT] + "\n... cut, ask for a smaller part"
        request = ", ".join(f"{k}={v}" for k, v in args.items())
        return self.evidence.add(name, request, text)

    def sql(self, query):
        from pramana.predictions import normal
        out = _table(*self.ws.select(query))
        self.ledger.seen_sql.add(normal(query) + "|")     # predicting this later would be cheating
        return out

    def _find(self, path):
        files = dict(self.ws.files())
        if path in files:
            return path, files[path]
        close = [n for n in files if n.endswith("/" + path.lstrip("./"))]
        if len(close) == 1:
            return close[0], files[close[0]]
        raise ValueError(f"no file {path}. Files: {', '.join(list(files)[:80])}")

    def read_file(self, path, start=1, end=150):
        name, f = self._find(path)
        if f.suffix.lower() in (".parquet", ".duckdb", ".db", ".sqlite", ".bundle"):
            raise ValueError("binary file, use sql or git_show")
        lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        body = "\n".join(f"{i}: {t[:400]}" for i, t in enumerate(lines[int(start) - 1:int(end)], int(start)))
        return f"{name} (lines {start}-{min(int(end), len(lines))} of {len(lines)})\n{body}"

    def search(self, pattern, path=""):
        """Regex search over text files. Newest matches matter most in logs, so show the last ones."""
        from pramana.workspace import TEXT
        rx, hits = re.compile(pattern, re.I), []
        for name, f in self.ws.files():
            if path in name and f.suffix.lower() in TEXT:
                for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if rx.search(line):
                        hits.append(f"{name}:{i}: {line[:400]}")
        if not hits:
            return f"(no match for {pattern})"
        return (f"{len(hits)} matches" + (", showing the last 25" if len(hits) > 25 else "") + "\n" + "\n".join(hits[-25:]))

    def git_show(self, hash):
        if not re.fullmatch(r"[0-9a-fA-F]{4,40}", str(hash)):
            raise ValueError("hash must be a commit hash")
        for repo in self.ws.repos:
            out = self.ws.git(repo, "show", "--date=format-local:%Y-%m-%d %H:%M:%S",
                              "--pretty=format:commit %h  %cd  %an%n%s%n", str(hash))
            if not out.startswith("git error"):
                return out
        raise ValueError(f"no commit {hash}")

    def lineage(self, component):
        c = component.lower()
        up, down = self.ws.reach(c, False), self.ws.reach(c, True)
        return (f"upstream of {c}: {', '.join(sorted(up)) or '(none known)'}\n"
                f"downstream of {c}: {', '.join(sorted(down)) or '(none known)'}")
