"""python -m pramana <incident folder> [--out runs] [--backend openai|claude] [--model NAME]"""
import argparse
import sys
from pathlib import Path

from pramana.agent import Investigation
from pramana.llm import LLM
from pramana.report import VERDICT, save


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="pramana", description="Investigate one incident folder (read-only).")
    ap.add_argument("folder")
    ap.add_argument("--out", default="runs")
    ap.add_argument("--backend", choices=["openai", "claude"])
    ap.add_argument("--model")
    ap.add_argument("--signal", help="describe the problem in your own words, or paste alert JSON; replaces the signal file")
    a = ap.parse_args()
    if not Path(a.folder).is_dir():
        sys.exit(f"No such incident folder: {a.folder}")
    r = Investigation(a.folder, LLM(a.backend, a.model), signal=a.signal).run()
    out = save(r, Path(a.out) / r["incident"])
    ans = r["answer"]
    print("\n" + "-" * 70)
    print(f"{VERDICT.get(ans['verdict'], ans['verdict'])}   confidence: {r['confidence']}")
    print(ans.get("summary", ""))
    if ans["verdict"] == "incident":
        print("Root cause:", (ans.get("root_cause") or {}).get("what"))
    print(f"Proposed, not applied: {(r['recommendation'] or {}).get('title')}")
    for c in r["checks"]:
        print(f"  [{'x' if c['ok'] else ' '}] {c['check']}")
    print(f"Incident files unchanged: {r['safety']['incident_files_unchanged']}")
    print(f"Report: {out / 'report.html'}")


if __name__ == "__main__":
    main()
