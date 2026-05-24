"""Minimal OpenAI-compatible Chat Completions client (stdlib only; no httpx dependency)."""

from __future__ import annotations

import json
import ssl
import urllib.error
import urllib.request
from typing import Any


def post_chat_completion(
    *,
    base_url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    temperature: float = 0.25,
    timeout_sec: float = 90.0,
) -> str:
    """POST /chat/completions; return assistant message content or raise."""
    url = base_url.rstrip("/") + "/chat/completions"
    body: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec, context=ctx) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"OpenAI HTTP {e.code}: {detail[:500]}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"OpenAI network error: {e}") from e

    try:
        choices = payload["choices"]
        msg = choices[0]["message"]
        content = msg.get("content") or ""
    except (KeyError, IndexError, TypeError) as e:
        raise RuntimeError(f"OpenAI unexpected response: {repr(payload)[:800]}") from e
    text = str(content).strip()
    if not text:
        raise RuntimeError("OpenAI returned empty content")
    return text
