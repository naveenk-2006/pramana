"""The monitor knows no fault. It must be quiet on a healthy platform and notice a broken one."""
from pathlib import Path

import pytest

import monitor.watch
from sandbox.live import LivePlatform


@pytest.fixture
def platform():
    p = LivePlatform(7)
    yield p
    p.close()


def test_quiet_when_healthy_then_alarm(platform):
    for _ in range(6):
        assert platform.tick()[0] == []
    alerts, truth = platform.tick(("code", "fct_revenue"))
    assert any("one week earlier" in a["message"] for a in alerts)
    assert truth["text"] not in str(alerts)


def test_failed_job_is_reported_with_the_empty_table(platform):
    alerts, _ = platform.tick(("password", "partner-api"))
    assert alerts[0]["source"] == "composer" and any("has no rows" in a["message"] for a in alerts)


def test_monitor_names_no_table_and_knows_no_fault():
    text = Path(monitor.watch.__file__).read_text(encoding="utf-8")
    assert not [w for w in ("mart_", "fct_", "stg_", "raw_", "ingest_", "breaker", "import sandbox") if w in text]
