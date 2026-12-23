"""Prints one hash over everything that decides how the agent behaves.  python -m eval.freeze"""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "pramana"
SKIP = {"report.py", "package.py", "__main__.py"}             # these only write files


def digest():
    h = hashlib.sha256()
    for f in sorted([*ROOT.rglob("*.py"), *ROOT.rglob("*.md"), *ROOT.rglob("*.yaml")]):
        if f.name not in SKIP:
            h.update(f.relative_to(ROOT).as_posix().encode() + f.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


if __name__ == "__main__":
    print(digest())
