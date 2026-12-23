"""Keeps the parcel platform running while somebody looks at it, and calls the agent when the monitor raises an alert.

Nobody has to start the investigation. The clock stops at the alarm, so that everybody sees the same state.
"""
import json
import random
import subprocess
import threading
import time

from sandbox import breaker
from sandbox.live import LivePlatform

TICK, AWAY = 7, 15              # seconds between two runs, and until we stop when nobody is looking


class Watch:
    def __init__(self, folder, answers, begin):
        self.folder, self.answers, self.begin = folder, answers, begin
        self.lock = threading.Lock()
        self.seen, self.on, self.auto = 0, False, False
        self._clear()

    def _clear(self):
        self.state, self.clock, self.checked, self.order, self.truth, self.alarm, self.error, self.next_at = "starting", None, 0, None, None, None, None, 0
        self.auto_at = random.randint(2, 4)                  # normal runs before auto mode breaks something

    def look(self):
        """The state for the page. Looking also keeps the platform running."""
        with self.lock:
            self.seen = time.time()
            if not self.on and self.state in ("starting", "running"):
                self.on = True
                threading.Thread(target=self._loop, daemon=True).start()
            return {"state": self.state, "clock": self.clock, "checked": self.checked, "auto": self.auto,
                    "broken": bool(self.order or self.truth) and not self.auto, "alarm": self.alarm,
                    "error": self.error, "next": max(0, round(self.next_at - time.time())) if self.state == "running" else None}

    def set_auto(self, on):
        """Auto mode: after a few normal runs something random breaks. The page does not say when."""
        with self.lock:
            if on and not self.auto:
                self.auto_at = self.checked + random.randint(2, 4)
            self.auto = on

    def break_it(self, what, where):
        choice = breaker.choose(what, where)
        with self.lock:
            if self.state != "running":
                raise RuntimeError("The platform is not running yet. Wait a few seconds.")
            if self.auto:
                raise RuntimeError("Auto mode is on. Stop it first.")
            if self.order or self.truth:
                raise RuntimeError("Something is already broken. Wait for the alarm.")
            self.order = choice
            self.next_at = min(self.next_at, time.time() + 2)

    def reset(self):
        with self.lock:
            if self.state in ("alarm", "failed"):
                self.auto = False                           # one alarm for each start of auto mode
                self._clear()

    def _loop(self):
        platform = None
        try:
            platform = LivePlatform()
            with self.lock:
                self.state, self.clock, self.next_at = "running", f"{platform.p.end:%d %b %H:%M}", time.time() + 3
            while True:
                time.sleep(0.2)
                with self.lock:
                    if time.time() - self.seen > AWAY and not (self.order or self.truth):
                        self.auto = False
                        self._clear()                       # the next visitor gets a new platform
                        return
                    if time.time() < self.next_at:
                        continue
                    if self.auto and not self.order and not self.truth and self.checked >= self.auto_at:
                        self.order = breaker.choose("surprise", "")
                    order, self.order = self.order, None
                    if order:
                        self.truth = {}
                alerts, truth = platform.tick(order)
                with self.lock:
                    self.truth = truth or self.truth
                    self.checked += 1
                    self.clock, self.next_at = f"{platform.p.end:%d %b %H:%M}", time.time() + TICK
                if alerts:
                    self._raise(platform, alerts)
                    return
        except (OSError, ValueError, subprocess.CalledProcessError) as e:
            print("live platform:", e)
            with self.lock:
                self.state, self.error = "failed", "The platform could not run. Check that git is installed and that there is free disk space."
        finally:
            if platform:
                platform.close()
            with self.lock:
                self.on = False

    def _raise(self, platform, alerts):
        name = f"case-{1 + max((int(d.name[5:]) for d in self.folder.glob('case-*') if d.name[5:].isdigit()), default=0)}"
        platform.export(self.folder / name, alerts)
        self.answers.mkdir(exist_ok=True)
        truth = self.truth or {"what": "Nothing", "text": "Nothing was broken. The monitor raised this alarm by itself.", "where": "", "station": None, "since": None}
        (self.answers / f"{name}.json").write_text(json.dumps(truth, indent=1), encoding="utf-8")
        run = why = None
        try:
            run = self.begin(f"broken/{name}")["id"]
        except Exception as e:                              # no model, or two investigations already running
            why = str(getattr(e, "detail", e))
        with self.lock:
            self.alarm = {"key": f"broken/{name}", "alerts": alerts, "run": run, "why": why}
            self.state = "alarm"
