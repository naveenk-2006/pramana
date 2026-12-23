"""Draw report.html again for saved runs, after a design change. The results themselves are not touched.
    python -m eval.rebuild_reports samples eval/results"""
import json
import sys
from pathlib import Path

from pramana import report

for top in sys.argv[1:]:
    for f in sorted(Path(top).rglob("diagnosis.json")):
        result = json.loads(f.read_text(encoding="utf-8"))
        if "schema_version" not in result and not (f.parent / "approval_package.json").exists():
            continue        # a run of the first version
        trace = f.parent / "trace.jsonl"
        result["trace"] = [json.loads(x) for x in trace.read_text(encoding="utf-8").splitlines()] if trace.exists() else []
        (f.parent / "report.html").write_text(report.html(result), encoding="utf-8")
        print(f.parent)
