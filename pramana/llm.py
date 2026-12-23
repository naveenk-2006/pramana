"""Talks to the model. Two backends, picked with environment variables (see .env.example).

openai : any OpenAI-compatible chat endpoint (Gemini, Groq, OpenAI, OpenRouter, local Ollama...)
claude : the Claude Code command line tool, with all of its own tools switched off
"""
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

import requests


def load_env(path=None):
    path = path or os.getenv("PRAMANA_ENV_FILE", ".env")
    if Path(path).exists():
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.strip().startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


class LLM:
    def __init__(self, backend=None, model=None):
        load_env()
        self.backend = backend or os.getenv("PRAMANA_BACKEND", "openai")
        names = [m.strip() for m in (model or os.getenv("PRAMANA_MODEL", "")).split(",") if m.strip()]
        self.model, self.spare = (names[0], names[1:]) if names else ("", [])     # "a,b": use b when a is overloaded
        self.used = []
        self.url = os.getenv("PRAMANA_BASE_URL", "").rstrip("/")
        self.key = os.getenv("PRAMANA_API_KEY", "")
        self.temperature = float(os.getenv("PRAMANA_TEMPERATURE", "0"))
        self.usage = {"calls": 0, "input_tokens": 0, "output_tokens": 0}
        self.version = self.model
        self.where = "Anthropic, through the Claude Code command line tool" if self.backend == "claude" else re.sub(r"^https?://([^/]+).*", r"\1", self.url)
        self.gap = 60 / float(os.getenv("PRAMANA_CALLS_PER_MINUTE") or 1e9)      # free plans allow only a few calls per minute
        self.last = 0.0
        if not self.model or (self.backend == "openai" and not self.url):
            raise SystemExit("No model is set. Copy .env.example to .env and fill it in, or run:  python run.py demo")

    def ask(self, system, messages):
        for attempt in range(5 + len(self.spare)):
            try:
                text = self._claude(system, messages) if self.backend == "claude" else self._openai(system, messages)
                self.usage["calls"] += 1
                if self.version not in self.used:
                    self.used.append(self.version)
                return text
            except (requests.RequestException, RuntimeError, subprocess.TimeoutExpired) as e:
                status = getattr(getattr(e, "response", None), "status_code", None)
                if attempt >= 4 or (status and status not in ((404,) if self.spare else ()) + (408, 429, 500, 502, 503, 504, 529)):
                    raise SystemExit(f"Model call failed: {e}")
                if attempt >= 1 and self.spare and status in (404, 429, 503):
                    self.model = self.version = self.spare.pop(0)
                    continue
                time.sleep(max(4 * 2 ** attempt, _asked_to_wait(getattr(e, "response", None))))

    def _openai(self, system, messages):
        time.sleep(max(0, self.last + self.gap - time.time()))
        self.last = time.time()
        body = {"model": self.model, "messages": [{"role": "system", "content": system}, *messages]}
        if self.temperature is not None:
            body["temperature"] = self.temperature
        r = requests.post(f"{self.url}/chat/completions", timeout=180, headers={"Authorization": f"Bearer {self.key}"}, json=body)
        if r.status_code == 400 and "temperature" in r.text and self.temperature is not None:
            self.temperature = None                                 # some new models do not accept it
            return self._openai(system, messages)
        if not r.ok:                                                # the reason is in the body, requests would hide it
            raise requests.HTTPError(f"{r.status_code} from {self.where}: {' '.join(r.text.split())[:300]}", response=r)
        d = r.json()
        use = d.get("usage") or {}
        self.usage["input_tokens"] += use.get("prompt_tokens", 0)
        self.usage["output_tokens"] += use.get("completion_tokens", 0)
        self.version = d.get("model", self.model)
        return ((d.get("choices") or [{}])[0].get("message") or {}).get("content") or ""      # some models return nothing at all, the agent asks again

    def _claude(self, system, messages):
        prompt = "\n\n".join(f"<{m['role']}>\n{m['content']}\n</{m['role']}>" for m in messages)
        prompt += "\n\nWrite only the next assistant message."
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:      # empty folder, nothing to look at
            Path(tmp, "system.txt").write_text(system, encoding="utf-8")
            r = subprocess.run(["claude", "-p", "--model", self.model, "--tools", "", "--setting-sources", "", "--strict-mcp-config",
                                "--no-session-persistence", "--system-prompt-file", "system.txt", "--output-format", "json"],
                               input=prompt, capture_output=True, text=True, encoding="utf-8", cwd=tmp, timeout=300)
        try:
            d = json.loads(r.stdout)
        except ValueError:
            raise RuntimeError((r.stderr or r.stdout)[:300])
        if d.get("is_error"):
            raise RuntimeError(str(d.get("result"))[:300])
        use = d["usage"]
        self.usage["input_tokens"] += use["input_tokens"] + use.get("cache_creation_input_tokens", 0) + use.get("cache_read_input_tokens", 0)
        self.usage["output_tokens"] += use["output_tokens"]
        self.version = ", ".join(d.get("modelUsage", {})) or self.model
        return d["result"]


def _asked_to_wait(response):
    """Seconds the provider asks us to wait: Retry-After header, or retryDelay in the body (Gemini)."""
    if response is None:
        return 0
    m = re.search(r'"retryDelay":\s*"(\d+)', response.text)
    value = response.headers.get("Retry-After") or (m and m.group(1)) or "0"
    return min(int(value) + 1, 90) if str(value).isdigit() else 0


def read_json(text):
    """Models like to wrap JSON in text or code fences. Take the first full object."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    start = text.find("{")
    while start != -1:
        try:
            return json.JSONDecoder(strict=False).raw_decode(text[start:])[0]
        except ValueError:
            start = text.find("{", start + 1)
    raise ValueError("no JSON object found")
