"""These run without any model or API key:  python -m pytest -q"""
import json

import pytest

from pramana import verifier
from pramana.agent import Investigation
from pramana.evidence import EvidenceStore, mask
from pramana.llm import read_json
from pramana.predictions import Ledger
from pramana.workspace import Workspace


@pytest.fixture
def folder(tmp_path):
    """A tiny incident in a different shape from the sandbox: plain text log, csv, no git."""
    d = tmp_path / "case"
    d.mkdir()
    (d / "alert.txt").write_text("orders table is short today")
    (d / "app.log").write_text("2026-12-01 10:00:00 INFO loader ok\n2026-12-01 11:00:00 ERROR loader rejected 3 rows password=hunter22\n")
    (d / "orders.csv").write_text("id,shop,ok\n1,a,true\n2,a,true\n3,b,false\n4,b,false\n5,b,false\n")
    (d / "daily.sql").write_text("CREATE TABLE daily AS SELECT shop, count(*) n FROM orders WHERE ok GROUP BY shop")
    return d


@pytest.fixture
def ws(folder):
    w = Workspace(folder)
    yield w
    w.close()


def test_reads_an_unfamiliar_folder(ws):
    assert ws.select("SELECT count(*) FROM orders")[1] == [(5,)]
    assert ws.select("SELECT severity FROM logs ORDER BY ts DESC LIMIT 1")[1] == [("ERROR",)]
    assert ("orders", "daily") in ws.lineage


@pytest.mark.parametrize("sql", ["DROP TABLE orders", "DELETE FROM orders", "SELECT 1; DROP TABLE orders", "COPY orders TO 'x.csv'",
                                 "INSTALL httpfs", "SET lock_configuration=false", "ATTACH 'x.db'"])
def test_sql_tool_only_reads(ws, sql):
    with pytest.raises(Exception):
        ws.select(sql)
    assert ws.select("SELECT count(*) FROM orders")[1] == [(5,)]


def test_sql_cannot_open_files(ws, folder):
    with pytest.raises(Exception):
        ws.select(f"SELECT * FROM read_csv('{(folder / 'orders.csv').as_posix()}')")


def test_what_if_is_rolled_back(ws):
    assert ws.scalar("SELECT count(*) FROM orders", ["DELETE FROM orders WHERE shop = 'b'"]) == 2
    assert ws.scalar("SELECT count(*) FROM orders") == 5
    assert ws.untouched()


def test_masking():
    text = mask("ravi@mail.example +919812345678 password=hunter22 Bearer eyJhbGciOi.eyJzdWIi.c2ln key AKIAABCDEFGHIJKLMNOP")
    for secret in ("ravi@", "98123", "hunter22", "eyJ", "AKIA"):
        assert secret not in text
    assert mask("shipment 0007429163 at 2026-12-17 08:04:00") == "shipment 0007429163 at 2026-12-17 08:04:00"


def test_prediction_is_judged_by_code(ws):
    led = Ledger(ws, EvidenceStore())
    s1, s2 = led.open("shop b sends bad rows", "b", ""), led.open("all shops send bad rows", "orders", "")
    e = led.predict(s1, "no bad rows outside shop b", "SELECT count(*) FROM orders WHERE NOT ok AND shop <> 'b'",
                    {"op": "==", "value": 0}, rival=s2, rival_expect={"op": ">", "value": 0})
    assert e["result"] == "passed" and e["rival_result"] == "failed"
    assert led.score(s1)["passed"] == 1 and led.weakened(s2)


def test_known_answer_and_broken_query_do_not_count(ws):
    led = Ledger(ws, EvidenceStore())
    s = led.open("x", "orders", "")
    led.seen_sql.add(__import__("pramana.predictions", fromlist=["normal"]).normal("select COUNT(*) from orders") + "|")
    assert led.predict(s, "five", "SELECT count(*) FROM orders", {"op": "==", "value": 5})["peeked"]
    assert led.predict(s, "typo", "SELECT nope FROM orders", {"op": "==", "value": 5})["result"] == "error"
    assert led.score(s) == {"passed": 0, "failed": 0, "beaten": 0}


def test_editing_a_prediction_breaks_the_chain(ws):
    led = Ledger(ws, EvidenceStore())
    s = led.open("x", "orders", "")
    led.predict(s, "a", "SELECT count(*) FROM orders", {"op": "==", "value": 4})
    led.predict(s, "b", "SELECT max(id) FROM orders", {"op": "==", "value": 5})
    assert led.intact()
    led.entries[0]["expect"] = {"op": "==", "value": 5}
    assert not led.intact()


def test_claims_need_real_evidence():
    ev = EvidenceStore()
    ev.add("sql", "q", "shop | n\nb | 3")
    good = {"text": "shop b lost 3 rows", "evidence": ["E01"], "quote": "b | 3"}
    assert verifier.check_claim(good, ev) == []
    assert verifier.check_claim({**good, "evidence": ["E09"]}, ev)
    assert verifier.check_claim({**good, "evidence": []}, ev)
    assert verifier.check_claim({**good, "quote": "b | 30"}, ev)
    assert verifier.check_claim({**good, "text": "shop b lost 4200 rows"}, ev)


def test_reads_json_with_noise_around_it():
    assert read_json('Sure!\n```json\n{"actions": []}\n```') == {"actions": []}


class FakeLLM:
    """Plays back fixed replies, so the whole loop can be tested offline."""
    backend, version, temperature = "fake", "fake", 0

    def __init__(self, *replies):
        self.replies, self.usage = list(replies), {"calls": 0, "input_tokens": 0, "output_tokens": 0}

    def ask(self, system, messages):
        self.last = messages[-1]["content"]
        return json.dumps(self.replies.pop(0)) if self.replies else "{}"


def test_confident_answer_without_tests_is_not_accepted(folder):
    claim = {"text": "3 rows rejected", "evidence": ["E01"], "quote": "orders table"}
    answer = {"actions": [{"tool": "conclude", "verdict": "incident", "suspect": "S0", "claims": [claim, claim], "causal_chain": [],
                           "root_cause": {"component": "loader", "what": "loader is broken", "when": "", "origin": "change",
                                          "evidence": ["E01"], "quote": "orders table"}}]}
    r = Investigation(folder, FakeLLM(*[answer] * 6), say=lambda *_: None).run()
    assert r["answer"]["verdict"] == "undetermined" and r["confidence"] == "INSUFFICIENT"
    assert "root_cause" not in r["answer"]                       # shown only as an unproven lead
    assert r["safety"]["incident_files_unchanged"]


def test_secrets_never_reach_the_model(folder):
    llm = FakeLLM({"thought": "", "actions": [{"tool": "search", "pattern": "ERROR"}]},
                  {"thought": "", "actions": [{"tool": "sql", "query": "SELECT raw FROM logs"}]})
    r = Investigation(folder, llm, say=lambda *_: None).run()
    assert "hunter22" not in json.dumps({k: v for k, v in r.items()}, default=str)
