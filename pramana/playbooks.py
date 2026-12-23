"""Investigation playbooks, one YAML file per failure class.

To add a failure class, put a new file in pramana/playbooks/ with the same six fields.
Nothing else has to change: the prompt, the tool and the checker read the folder.
A playbook gives directions. It is not evidence, so it gets no evidence id and cannot be cited.
"""
from pathlib import Path

import yaml

FOLDER = Path(__file__).parent / "playbooks"
FIELDS = ("name", "when", "look_at", "usual_suspects", "good_tests", "usual_fixes")


def load(folder=FOLDER):
    books = {}
    for f in sorted(Path(folder).glob("*.yaml")):
        d = yaml.safe_load(f.read_text(encoding="utf-8"))
        missing = [k for k in FIELDS if not d.get(k)]
        if missing:
            raise ValueError(f"playbook {f.name} has no {', '.join(missing)}")
        books[f.stem] = d
    return books


def index(books):
    return "\n".join(f"- {key} ({b['name']}): {b['when']}" for key, b in books.items())


def show(books, key, fixes=False):
    if key not in books:
        raise ValueError(f"no playbook {key}. Playbooks: {', '.join(books)}")
    b = books[key]
    parts = [("Look at", "look_at"), ("Usual suspects", "usual_suspects"), ("Good tests", "good_tests")] + ([("Usual fixes", "usual_fixes")] if fixes else [])
    return f"PLAYBOOK {key}: {b['when']}\n" + "\n".join(f"{title}:\n" + "\n".join(f"- {x}" for x in b[field]) for title, field in parts)


def for_domain(books, domain):
    """The playbook whose class name was given in the answer, or the generic one."""
    text = str(domain or "").lower()
    return next((k for k, b in books.items() if b["name"].lower() == text), "generic")
