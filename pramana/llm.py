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


def load_env(path=".env"):
    if Path(path).exists():
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.strip().startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


class LLM:
    def __init__(self, backend=None, model=None):
        load_env()
        self.backend = backend or os.getenv("PRAMANA_BACKEND", "openai")
        self.model = model or os.getenv("PRAMANA_MODEL", "")
        self.url = os.getenv("PRAMANA_BASE_URL", "").rstrip("/")
        self.key = os.getenv("PRAMANA_API_KEY", "")
        self.temperature = float(os.getenv("PRAMANA_TEMPERATURE", "0"))
        self.usage = {"calls": 0, "input_tokens": 0, "output_tokens": 0}
        self.version = self.model
        if not self.model or (self.backend == "openai" and not self.url):
            raise SystemExit("No model is set. Copy .env.example to .env and fill it in, or run:  python run.py demo")

    def ask(self, system, messages):
        for attempt in range(5):
            try:
                text = self._claude(system, messages) if self.backend == "claude" else self._openai(system, messages)
                self.usage["calls"] += 1
                return text
            except (requests.RequestException, RuntimeError, subprocess.TimeoutExpired) as e:
                status = getattr(getattr(e, "response", None), "status_code", None)
                if attempt == 4 or (status and status not in (408, 429, 500, 502, 503, 504, 529)):
                    raise SystemExit(f"Model call failed: {e}")
                time.sleep(4 * 2 ** attempt)

    def _openai(self, system, messages):
        r = requests.post(f"{self.url}/chat/completions", timeout=180, headers={"Authorization": f"Bearer {self.key}"},
                          json={"model": self.model, "temperature": self.temperature,
                                "messages": [{"role": "system", "content": system}, *messages]})
        r.raise_for_status()
        d = r.json()
        use = d.get("usage") or {}
        self.usage["input_tokens"] += use.get("prompt_tokens", 0)
        self.usage["output_tokens"] += use.get("completion_tokens", 0)
        self.version = d.get("model", self.model)
        return d["choices"][0]["message"]["content"] or ""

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
