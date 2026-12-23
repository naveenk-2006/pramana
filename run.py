"""One command for everything. Needs only Python 3.10+ and git.

  python run.py                      set up, then open the web app
  python run.py demo                 investigate one incident in the terminal
  python run.py investigate FOLDER   investigate any incident folder
  python run.py test                 run the unit tests (no API key needed)
  python run.py eval                 run the evaluation
  python run.py sandbox              generate the 16 practice incidents again
"""
import os
import socket
import subprocess
import sys
import threading
import time
import venv
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def setup():
    if not PY.exists():
        print("Creating .venv ...")
        venv.create(ROOT / ".venv", with_pip=True)
    mark = ROOT / ".venv" / "installed.txt"
    wanted = (ROOT / "requirements.txt").read_text()
    if not mark.exists() or mark.read_text() != wanted:
        print("Installing packages ...")
        subprocess.run([PY, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", "requirements.txt"], cwd=ROOT, check=True)
        mark.write_text(wanted)


def call(*args):
    return subprocess.run([PY, *args], cwd=ROOT).returncode


def has_model():
    env = (ROOT / ".env").read_text(encoding="utf-8") if (ROOT / ".env").exists() else ""
    return bool(os.getenv("PRAMANA_MODEL")) or any(
        line.startswith("PRAMANA_MODEL=") and line.split("=", 1)[1].strip() for line in env.splitlines())


def demo():
    if has_model():
        code = call("-m", "pramana", "incidents/inc-03")
        report = ROOT / "runs/inc-03/report.html"
    else:
        print("\nNo model is configured, so here is a recorded run (samples/inc-03).")
        print("To run it live: copy .env.example to .env, fill it in, then run this again.\n")
        code, report = 0, ROOT / "samples/inc-03/report.html"
    if code == 0 and report.exists():
        print(f"Opening {report}")
        webbrowser.open(report.as_uri())
    return code


def app():
    with socket.socket() as s:                           # use another port if 8000 is taken
        port = 8000 if s.connect_ex(("127.0.0.1", 8000)) else 0
    if not port:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    print(f"\nPramana is running at {url}   (stop with Ctrl+C)")

    def open_when_ready():
        for _ in range(120):
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    webbrowser.open(url)
                    return
            time.sleep(0.5)

    threading.Thread(target=open_when_ready, daemon=True).start()
    try:
        return call("-m", "uvicorn", "web.server:app", "--port", str(port), "--log-level", "warning")
    except KeyboardInterrupt:
        return 0


def main():
    cmd, rest = (sys.argv[1] if len(sys.argv) > 1 else "app"), sys.argv[2:]
    if cmd in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    setup()
    if cmd == "app":
        return app()
    if cmd == "demo":
        return demo()
    if cmd == "investigate" and rest:
        first = str(Path(rest[0]).resolve())
        return call("-m", "pramana", first, *rest[1:])
    if cmd == "test":
        return call("-m", "pytest", "-q")
    if cmd == "eval":
        return call("-m", "eval.run", *rest)
    if cmd == "sandbox":
        return call("-m", "sandbox.make", *rest)
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
