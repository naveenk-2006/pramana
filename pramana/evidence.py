"""Masking and the evidence store.

Everything a tool returns is masked first, then saved with an id (E01, E02...) and a hash.
The model only sees the masked text, and may only cite these ids.
"""
import hashlib
import re

RULES = [
    ("PRIVATE_KEY", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)", re.S)),
    ("TOKEN", re.compile(r"\beyJ[\w-]{5,}\.[\w-]+(?:\.[\w-]+)?")),
    ("TOKEN", re.compile(r"(?i)(?<=bearer )[\w.~+/=-]{8,}")),
    ("KEY", re.compile(r"\b(?:AIza[\w-]{30,}|AKIA[0-9A-Z]{16}|gh[pousr]_\w{30,}|sk-[\w-]{20,}|xox[abpr]-[\w-]{10,})")),
    ("SECRET", re.compile(r"(?i)((?:password|passwd|pwd|secret|api_?key|access_?token|client_secret)[\"']?\s*[:=]\s*[\"']?)([^\s\"',;}]{4,})")),
    ("CARD", re.compile(r"\b(?:\d{4}[ -]){3}\d{4}\b")),
    ("PHONE", re.compile(r"(?<![\w.])\+91[ -]?\d{5}[ -]?\d{5}\b|(?<![\w.])\+\d{1,3}[ -]\d{3,5}[ -]\d{3,5}(?:[ -]\d{2,5})?\b")),
    ("URL_LOGIN", re.compile(r"(?<=://)[^\s/:@]+:[^\s/@]+(?=@)")),
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
]


def mask(text):
    text = str(text)
    for label, rule in RULES:
        if label == "SECRET":
            text = rule.sub(r"\1[SECRET]", text)
        elif label == "EMAIL":
            # same person keeps the same tag, so the agent can still say "same author"
            text = rule.sub(lambda m: "[EMAIL-" + hashlib.sha256(m.group(0).lower().encode()).hexdigest()[:4] + "]", text)
        else:
            text = rule.sub(f"[{label}]", text)
    return text


class EvidenceStore:
    def __init__(self):
        self.items = {}

    def add(self, tool, request, text):
        eid = f"E{len(self.items) + 1:02d}"
        text = mask(text)
        self.items[eid] = {"id": eid, "tool": tool, "request": mask(request), "text": text,
                           "sha256": hashlib.sha256(text.encode()).hexdigest()}
        return eid, text

    def has(self, eid):
        return eid in self.items

    def about_now(self, eid):
        """The text without old incidents. What happened in September does not prove what broke today."""
        e = self.items[eid]
        if "past_incident" in e["request"].lower():
            return ""
        return "\n".join(line for line in self.text(eid).splitlines() if "past_incident" not in line.lower())

    def text(self, eid):
        # the request counts too: a query like "WHERE hub='HYD'" is part of what was observed
        e = self.items[eid]
        return e["request"] + "\n" + e["text"]
