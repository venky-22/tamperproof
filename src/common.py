"""Shared helpers for the TAMPERPROOF experiment."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CLAIMS = DATA / "claims.jsonl"
MUTATED = DATA / "mutated.jsonl"
LOG_DIR = DATA / "logs"


def load_local_env() -> None:
    """Load KEY=VALUE settings from .env (git-ignored) without printing or copying secrets.

    The file defaults to <repo>/.env; set TAMPERPROOF_ENV_FILE to use another location.
    Variables already set in the environment take precedence.
    """
    path = Path(os.environ.get("TAMPERPROOF_ENV_FILE", str(ROOT / ".env")))
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def chat(model: str, messages: list[dict[str, str]], *, temperature: float = 0.0,
         max_tokens: int = 1200) -> tuple[str, dict[str, Any]]:
    """Call an OpenAI-compatible chat endpoint and return content plus safe metadata."""
    load_local_env()
    base = os.environ.get("LLM_BASE_URL", "").rstrip("/")
    key = os.environ.get("LLM_API_KEY", "")
    if not base or not key:
        raise RuntimeError("LLM_BASE_URL or LLM_API_KEY is missing")
    body = json.dumps({"model": model, "messages": messages, "temperature": temperature,
                       "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(base + "/chat/completions", data=body, method="POST",
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    started = time.monotonic()
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=120) as response:
                result = json.loads(response.read())
            break
        except urllib.error.HTTPError as exc:
            # Keep provider body out of logs; it may echo request metadata.
            if exc.code != 429 and not 500 <= exc.code < 600:
                raise RuntimeError(f"LLM API returned HTTP {exc.code}") from None
            if attempt == 4:
                raise RuntimeError(f"LLM API remained unavailable (HTTP {exc.code}) after retries") from None
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            try:
                delay = float(retry_after) if retry_after else min(10 * (2 ** attempt), 60)
            except ValueError:
                delay = min(10 * (2 ** attempt), 60)
            time.sleep(max(1, min(delay, 120)))
        except OSError:
            if attempt == 4:
                raise RuntimeError("LLM API timed out after retries") from None
            time.sleep(min(10 * (2 ** attempt), 60))
    elapsed = time.monotonic() - started
    content = result["choices"][0]["message"].get("content", "")
    usage = result.get("usage", {})
    metadata = {"requested_model": model, "returned_model": result.get("model"),
                "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": usage.get("completion_tokens"),
                "elapsed_seconds": round(elapsed, 3),
                "cost_usd": usage.get("cost_usd", usage.get("cost"))}
    return content, metadata


def list_models() -> list[dict[str, Any]]:
    """List provider models using a non-billable GET request."""
    load_local_env()
    base = os.environ.get("LLM_BASE_URL", "").rstrip("/")
    key = os.environ.get("LLM_API_KEY", "")
    if not base or not key:
        raise RuntimeError("LLM_BASE_URL or LLM_API_KEY is missing")
    req = urllib.request.Request(base + "/models", headers={"Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=20) as response:
        body = json.loads(response.read())
    return body.get("data", body.get("models", []))


def json_from_text(text: str) -> Any:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    return json.loads(text)
