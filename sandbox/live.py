"""The parcel platform as a running system: one more pipeline run at every tick.

Three parts are kept apart: breaker.py breaks this platform, monitor/ watches it, and the agent in pramana/ only gets
an exported copy after the monitor has raised an alert.
"""
import random
import tempfile
from datetime import datetime, timedelta

from monitor.watch import check
from sandbox import breaker, faults
from sandbox.platform import STEP, Platform


class LivePlatform:
    def __init__(self, seed=None):
        seed = random.SystemRandom().randint(1, 10**9) if seed is None else seed
        rng = random.Random(seed)
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        end = datetime(2026, 12, rng.choice([8, 9, 10, 15, 16, 17]), rng.choice([8, 12]))
        self.p = Platform(seed, end, self.tmp.name)
        faults.noise(self.p)
        faults.busy(self.p)
        self.p.run_all()                              # 16 days of history

    def tick(self, broken=None):
        """The next run, then one look by the monitor. broken = (what, where) breaks something just before the run."""
        p, truth = self.p, None
        p.end += STEP
        if broken:
            truth = breaker.apply(p, *broken)
        p._apply_commits(p.end)
        if not p.paused_from or p.end < p.paused_from:
            p._run_once(p.end)
        self.now = p.end + timedelta(minutes=p.rng.randint(35, 70))
        rules = (p.repo / "monitoring/freshness.yaml").read_text(encoding="utf-8")
        return check(p.db, p.runs, p.logs, rules, self.now), truth

    def export(self, out, alerts):
        """Save what an engineer could see at this moment. What was broken is not in it."""
        stamp = self.now.strftime("%Y-%m-%d %H:%M:%S")
        signal = [{"signal_id": f"SIG-{self.p.rng.randint(1000, 9999)}", "raised_at": stamp, **a} for a in alerts]
        self.p.save(out, signal[0] if len(signal) == 1 else signal)

    def close(self):
        self.p.db.close()
        self.tmp.cleanup()
