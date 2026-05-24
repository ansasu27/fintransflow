"""Pluggable translation backends: OpenAI-compatible chat (when configured) or mock."""

from __future__ import annotations

import errno
import json
import logging
import os
import re
import socket
import urllib.error
from dataclasses import dataclass
from typing import Protocol

from app.config import settings
from app.shared.contracts import TranslationResultSource
from app.translation_intel_core.services.openai_translation_client import post_chat_completion

logger = logging.getLogger(__name__)


def _is_console_debug_logging() -> bool:
    return settings.environment.strip().lower() in ("development", "dev", "local")


def _sanitize_provider_error_message(msg: str, *, max_len: int = 512) -> str:
    """Strip secrets and truncate for logs and API metadata."""
    s = msg.replace("\r", " ").replace("\n", " ").strip()
    s = re.sub(r"(?i)Bearer\s+\S+", "Bearer <redacted>", s)
    s = re.sub(r"(?i)Authorization:\s*[^\s]+", "Authorization: <redacted>", s)
    s = re.sub(r"sk-[A-Za-z0-9]{12,}", "sk-<redacted>", s)
    if len(s) > max_len:
        s = s[: max_len - 1] + "…"
    return s


def classify_openai_translation_failure(exc: BaseException) -> tuple[str, str]:
    """
    Map an exception from the OpenAI-compatible client stack to (provider_error_kind, safe_message).

    ``safe_message`` is suitable for persistence and logs (no auth headers / API key material).
    """
    raw_main = str(exc).strip() or repr(exc)
    safe_main = _sanitize_provider_error_message(raw_main)

    chain: list[BaseException] = []
    seen: set[int] = set()
    cur: BaseException | None = exc
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        chain.append(cur)
        cur = cur.__cause__

    for inner in chain:
        if isinstance(inner, (TimeoutError, socket.timeout)):
            return "timeout", safe_main
        if isinstance(inner, json.JSONDecodeError):
            return "malformed_response", safe_main
        if isinstance(inner, urllib.error.URLError):
            r = inner.reason
            if isinstance(r, (TimeoutError, socket.timeout)):
                return "timeout", safe_main
            return "network_error", safe_main
        if isinstance(inner, OSError):
            no = inner.errno
            if no == errno.ETIMEDOUT:
                return "timeout", safe_main
            if no in (errno.ECONNREFUSED, errno.ECONNRESET, errno.EHOSTUNREACH, errno.ENETUNREACH, errno.ENOTCONN):
                return "network_error", safe_main
        if isinstance(inner, urllib.error.HTTPError):
            c = inner.code
            if c in (401, 403):
                return "authentication_error", safe_main
            if c == 404:
                low = safe_main.lower()
                if any(
                    x in low
                    for x in (
                        "model",
                        "does not exist",
                        "not found",
                        "invalid_model",
                        "model_not_found",
                    )
                ):
                    return "model_not_found", safe_main
                return "unknown", safe_main
            if c == 400:
                return "malformed_request", safe_main
            if c == 429:
                return "rate_limit", safe_main
            if c >= 500:
                return "server_error", safe_main

    low = raw_main.lower()
    if "timed out" in low or "timeout" in low:
        return "timeout", safe_main
    if "network error" in low:
        return "network_error", safe_main
    m = re.search(r"OpenAI HTTP (\d{3})\s*:", raw_main)
    if m:
        code = int(m.group(1))
        if code in (401, 403):
            return "authentication_error", safe_main
        if code == 404:
            low2 = safe_main.lower()
            if any(
                x in low2
                for x in (
                    "model",
                    "does not exist",
                    "not found",
                    "invalid_model",
                    "model_not_found",
                )
            ):
                return "model_not_found", safe_main
            return "unknown", safe_main
        if code == 400:
            return "malformed_request", safe_main
        if code == 429:
            return "rate_limit", safe_main
        if code >= 500:
            return "server_error", safe_main
    if "unexpected response" in low or "empty content" in low or "invalid json" in low:
        return "malformed_response", safe_main

    return "unknown", safe_main


@dataclass(frozen=True)
class OpenAITranslationOutcome:
    target_text: str
    result_source: TranslationResultSource
    provider_error_kind: str | None = None
    provider_error_message: str | None = None


class TranslationProvider(Protocol):
    """Generates target text when TM does not supply a usable hit."""

    provider_name: str

    def translate(
        self,
        source_text: str,
        *,
        source_lang: str,
        target_lang: str,
        segment_id: str,
        applied_glossary_entry_ids: list[str],
        glossary_constraints: list[dict[str, str]] | None = None,
    ) -> str:
        """Return target-language text for the segment."""
        ...


class MockTranslationProvider:
    """Deterministic stub for tests, local dev, and OpenAI fallback (no network)."""

    provider_name = "mock-deterministic"

    def translate(
        self,
        source_text: str,
        *,
        source_lang: str,
        target_lang: str,
        segment_id: str,
        applied_glossary_entry_ids: list[str],
        glossary_constraints: list[dict[str, str]] | None = None,
    ) -> str:
        _ = source_lang
        _ = segment_id
        _ = glossary_constraints
        gloss = ""
        if applied_glossary_entry_ids:
            gloss = "|glossary:" + ",".join(applied_glossary_entry_ids)
        return f"[{target_lang}]{source_text}{gloss}"


def _openai_effective_api_key() -> str | None:
    raw = (settings.openai_api_key or "").strip() or (os.environ.get("OPENAI_API_KEY") or "").strip()
    return raw or None


def get_default_translation_provider() -> TranslationProvider:
    """Use OpenAI-compatible MT when an API key is set; otherwise mock."""
    key = _openai_effective_api_key()
    if key:
        return OpenAITranslationProvider(
            api_key=key,
            base_url=settings.openai_base_url,
            model=settings.openai_translation_model,
        )
    return MockTranslationProvider()


def _build_glossary_instruction(constraints: list[dict[str, str]] | None) -> str:
    if not constraints:
        return ""
    lines = [
        "Glossary constraints (must be respected in the translation; prefer the given target wording):",
    ]
    for c in constraints:
        src = c.get("source_term", "").strip()
        pref = c.get("preferred_target", "").strip()
        forbid = c.get("forbidden", "").strip()
        if not src or not pref:
            continue
        line = f"- Source term: {src!r} → use preferred target: {pref!r}"
        if forbid:
            line += f"; do not use: {forbid!r}"
        lines.append(line)
    return "\n".join(lines) if len(lines) > 1 else ""


def _primary_lang_tag(target_lang: str) -> str:
    return target_lang.strip().lower().replace("_", "-").split("-", 1)[0]


def _count_ascii_latin_letters(text: str) -> int:
    return sum(1 for c in text if ("A" <= c <= "Z") or ("a" <= c <= "z"))


def _count_non_latin_script_units(text: str) -> int:
    """
    Characters that indicate the segment is not predominantly English script:
    Han, extensions, CJK punctuation, kana, Hangul (coarse heuristic for live-output checks).
    """
    n = 0
    for c in text:
        o = ord(c)
        if (
            0x4E00 <= o <= 0x9FFF
            or 0x3400 <= o <= 0x4DBF
            or 0x20000 <= o <= 0x2A6DF
            or 0x3000 <= o <= 0x303F
            or 0x3040 <= o <= 0x30FF
            or 0x31F0 <= o <= 0x31FF
            or 0xAC00 <= o <= 0xD7A3
        ):
            n += 1
    return n


def live_openai_output_fails_target_script(text: str, target_lang: str) -> bool:
    """
    True when model output is implausible for the requested target language (en/zh only).

    Used to reject echo-source completions (e.g. Chinese body with an [en] prefix stripped away).
    Other target languages are not checked (returns False).
    """
    prim = _primary_lang_tag(target_lang)
    non_lat = _count_non_latin_script_units(text)
    lat = _count_ascii_latin_letters(text)
    total = non_lat + lat
    if total < 3:
        return False
    if prim == "en":
        if lat == 0 and non_lat >= 2:
            return True
        return non_lat / total >= 0.55
    if prim in ("zh", "cmn", "yue", "wuu"):
        if non_lat == 0 and lat >= 3:
            return True
        return lat / total >= 0.55
    return False


def strip_redundant_target_lang_bracket_prefix(text: str, target_lang: str) -> str:
    """
    Remove a single leading `[tag]` prefix when tag matches the declared target locale.

    Models occasionally echo a locale tag; this is not part of the mock provider (mock uses
    a different pattern) but may appear in live completions. Does not strip arbitrary brackets.
    """
    s = text.strip()
    m = re.match(r"^\[([^\]]{1,32})\]\s*", s)
    if not m:
        return s
    tag = m.group(1).strip().lower().replace("_", "-")
    tl = target_lang.strip().lower().replace("_", "-")
    if not tag or not tl:
        return s
    prim = tl.split("-", 1)[0]
    tag_prim = tag.split("-", 1)[0]
    if tag == tl or tag == prim or tl.startswith(tag + "-") or tag.startswith(prim + "-") or tag_prim == prim:
        return s[m.end() :].strip()
    return s


_OPENAI_SYSTEM_MESSAGE = """You are a senior translator for financial, corporate, and regulated-business documents.

Return exactly one thing: the translated segment written entirely in the TARGET language named in the user message (BCP-47).

Mandatory behavior:
- Perform a real translation from the SOURCE language into the TARGET language. The response must read naturally in the target language, not remain in the source language.
- Do not echo, quote, copy, summarize, or bilingual-repeat the source segment. Do not output the source text unchanged.
- Do not add locale codes, tags, or labels before or after the translation (for example [en], [zh-CN], "Translation:", or markdown fences). Do not wrap the answer in quotes.
- Do not add explanations, notes, apologies, or any characters outside the translated segment itself.
- Preserve numbers, percentages, dates, currency amounts, and established proper nouns unless the glossary in the user message requires otherwise.
- Apply every glossary constraint from the user message whenever the source segment uses those terms.
"""


def _build_openai_user_message(
    *,
    source_lang: str,
    target_lang: str,
    source_text: str,
    glossary_constraints: list[dict[str, str]] | None,
) -> str:
    gloss = _build_glossary_instruction(glossary_constraints)
    gloss_section = (
        gloss
        if gloss
        else "No glossary rows supplied for this segment — choose standard target-language terminology."
    )
    body = source_text.strip()
    return (
        f"Source language (BCP-47): {source_lang}\n"
        f"Target language (BCP-47): {target_lang}\n"
        "\n"
        "## Glossary / terminology\n"
        f"{gloss_section}\n"
        "\n"
        "## Segment to translate\n"
        "Produce only the target-language translation of the segment below. "
        "Do not include the source language version, do not add headings, and do not add [lang] prefixes.\n"
        "\n"
        "---\n"
        f"{body}\n"
        "---"
    )


class OpenAITranslationProvider:
    """Real MT via OpenAI-compatible `/v1/chat/completions`. Falls back to mock on any error."""

    provider_name = "openai-chat"

    def __init__(self, *, api_key: str, base_url: str, model: str) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._fallback = MockTranslationProvider()

    def translate_detailed(
        self,
        source_text: str,
        *,
        source_lang: str,
        target_lang: str,
        segment_id: str,
        applied_glossary_entry_ids: list[str],
        glossary_constraints: list[dict[str, str]] | None = None,
    ) -> OpenAITranslationOutcome:
        """Return target text, result_source, and optional sanitized provider error metadata."""
        user = _build_openai_user_message(
            source_lang=source_lang,
            target_lang=target_lang,
            source_text=source_text,
            glossary_constraints=glossary_constraints,
        )
        try:
            raw = post_chat_completion(
                base_url=self._base_url,
                api_key=self._api_key,
                model=self._model,
                messages=[
                    {"role": "system", "content": _OPENAI_SYSTEM_MESSAGE},
                    {"role": "user", "content": user},
                ],
                temperature=0.15,
            )
            text = strip_redundant_target_lang_bracket_prefix(raw, target_lang)
            if live_openai_output_fails_target_script(text, target_lang):
                text = self._fallback.translate(
                    source_text,
                    source_lang=source_lang,
                    target_lang=target_lang,
                    segment_id=segment_id,
                    applied_glossary_entry_ids=applied_glossary_entry_ids,
                    glossary_constraints=glossary_constraints,
                )
                return OpenAITranslationOutcome(
                    target_text=text,
                    result_source=TranslationResultSource.INVALID_LIVE_OUTPUT,
                    provider_error_kind="invalid_live_script",
                    provider_error_message=(
                        "Model completion failed target-language script validation (en/zh heuristic); "
                        "mock translator output stored instead."
                    ),
                )
            return OpenAITranslationOutcome(
                target_text=text,
                result_source=TranslationResultSource.OPENAI_SUCCESS,
                provider_error_kind=None,
                provider_error_message=None,
            )
        except Exception as exc:
            kind, safe_msg = classify_openai_translation_failure(exc)
            if _is_console_debug_logging():
                logger.warning(
                    "OpenAITranslationProvider: falling back to mock (kind=%s, segment_id=%s): %s",
                    kind,
                    segment_id,
                    safe_msg,
                )
            text = self._fallback.translate(
                source_text,
                source_lang=source_lang,
                target_lang=target_lang,
                segment_id=segment_id,
                applied_glossary_entry_ids=applied_glossary_entry_ids,
                glossary_constraints=glossary_constraints,
            )
            return OpenAITranslationOutcome(
                target_text=text,
                result_source=TranslationResultSource.MOCK_FALLBACK,
                provider_error_kind=kind,
                provider_error_message=safe_msg,
            )

    def translate(
        self,
        source_text: str,
        *,
        source_lang: str,
        target_lang: str,
        segment_id: str,
        applied_glossary_entry_ids: list[str],
        glossary_constraints: list[dict[str, str]] | None = None,
    ) -> str:
        return self.translate_detailed(
            source_text,
            source_lang=source_lang,
            target_lang=target_lang,
            segment_id=segment_id,
            applied_glossary_entry_ids=applied_glossary_entry_ids,
            glossary_constraints=glossary_constraints,
        ).target_text
