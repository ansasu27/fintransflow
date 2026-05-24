"""OpenAI translation provider wiring and fallback."""

import logging

import pytest

from app.shared.contracts import TranslationResultSource
from app.translation_intel_core.services.translation_providers import (
    MockTranslationProvider,
    OpenAITranslationProvider,
    classify_openai_translation_failure,
    get_default_translation_provider,
    live_openai_output_fails_target_script,
    strip_redundant_target_lang_bracket_prefix,
)


def test_get_default_without_api_key_is_mock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("FINTRANS_OPENAI_API_KEY", "")
    from app.config import settings

    monkeypatch.setattr(settings, "openai_api_key", None, raising=False)
    p = get_default_translation_provider()
    assert isinstance(p, MockTranslationProvider)


def test_openai_provider_falls_back_to_mock_on_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(**_kwargs: object) -> str:
        raise RuntimeError("simulated API failure")

    monkeypatch.setattr(
        "app.translation_intel_core.services.translation_providers.post_chat_completion",
        _boom,
    )
    p = OpenAITranslationProvider(api_key="sk-test", base_url="https://api.openai.com/v1", model="gpt-4o-mini")
    out = p.translate(
        "Revenue grew.",
        source_lang="en",
        target_lang="zh",
        segment_id="seg-1",
        applied_glossary_entry_ids=[],
        glossary_constraints=None,
    )
    assert out == "[zh]Revenue grew."


def test_openai_provider_passes_glossary_into_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def _fake_post(**kwargs: object) -> str:
        captured.update(kwargs)
        return "OK"

    monkeypatch.setattr(
        "app.translation_intel_core.services.translation_providers.post_chat_completion",
        _fake_post,
    )
    p = OpenAITranslationProvider(api_key="sk-test", base_url="https://api.openai.com/v1", model="gpt-4o-mini")
    constraints = [{"source_term": "TSMC", "preferred_target": "台积电", "forbidden": "Taiwan Semi"}]
    p.translate(
        "TSMC announced.",
        source_lang="en",
        target_lang="zh",
        segment_id="seg-2",
        applied_glossary_entry_ids=["gl-0002"],
        glossary_constraints=constraints,
    )
    messages = captured["messages"]
    assert isinstance(messages, list)
    system = messages[0]["content"]
    user = messages[1]["content"]
    assert isinstance(system, str) and isinstance(user, str)
    assert "TARGET language" in system or "target language" in system.lower()
    assert "do not echo" in system.lower() or "Do not echo" in system
    assert "Source language" in user
    assert "Target language" in user
    assert "TSMC" in user
    assert "台积电" in user
    assert "TSMC announced." in user


def test_strip_redundant_target_lang_bracket_prefix() -> None:
    assert strip_redundant_target_lang_bracket_prefix("[en]Net income rose.", "en-US") == "Net income rose."
    assert strip_redundant_target_lang_bracket_prefix("[zh-CN]收入增长。", "zh-CN") == "收入增长。"
    assert strip_redundant_target_lang_bracket_prefix("  [EN]  Hello", "en") == "Hello"
    assert strip_redundant_target_lang_bracket_prefix("[de]Umsatz", "en") == "[de]Umsatz"


def test_openai_translate_detailed_success_vs_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    p = OpenAITranslationProvider(api_key="sk-test", base_url="https://api.openai.com/v1", model="gpt-4o-mini")

    def _ok(**_kwargs: object) -> str:
        return "Translated."

    monkeypatch.setattr(
        "app.translation_intel_core.services.translation_providers.post_chat_completion",
        _ok,
    )
    ok = p.translate_detailed(
        "你好",
        source_lang="zh",
        target_lang="en",
        segment_id="s1",
        applied_glossary_entry_ids=[],
        glossary_constraints=None,
    )
    assert ok.target_text == "Translated."
    assert ok.result_source == TranslationResultSource.OPENAI_SUCCESS
    assert ok.provider_error_kind is None
    assert ok.provider_error_message is None

    def _boom(**_kwargs: object) -> str:
        raise RuntimeError("fail")

    monkeypatch.setattr(
        "app.translation_intel_core.services.translation_providers.post_chat_completion",
        _boom,
    )
    fb = p.translate_detailed(
        "你好",
        source_lang="zh",
        target_lang="en",
        segment_id="s1",
        applied_glossary_entry_ids=[],
        glossary_constraints=None,
    )
    assert fb.result_source == TranslationResultSource.MOCK_FALLBACK
    assert fb.target_text == "[en]你好"
    assert fb.provider_error_kind == "unknown"
    assert fb.provider_error_message == "fail"


def test_openai_provider_strips_erroneous_locale_prefix_from_model_output(monkeypatch: pytest.MonkeyPatch) -> None:
    def _fake_post(**_kwargs: object) -> str:
        return "[zh]本季度收入显著增长。"

    monkeypatch.setattr(
        "app.translation_intel_core.services.translation_providers.post_chat_completion",
        _fake_post,
    )
    p = OpenAITranslationProvider(api_key="sk-test", base_url="https://api.openai.com/v1", model="gpt-4o-mini")
    out = p.translate(
        "季度收入增长。",
        source_lang="zh",
        target_lang="zh",
        segment_id="seg-x",
        applied_glossary_entry_ids=[],
        glossary_constraints=None,
    )
    assert out == "本季度收入显著增长。"
    assert not out.startswith("[")


def test_openai_zh_target_invalidates_predominantly_english_model_output(monkeypatch: pytest.MonkeyPatch) -> None:
    """Echo/wrong-language completion: English body for Chinese target → mock + invalid_live_output."""

    def _fake_post(**_kwargs: object) -> str:
        return "[zh]Quarterly revenue increased."

    monkeypatch.setattr(
        "app.translation_intel_core.services.translation_providers.post_chat_completion",
        _fake_post,
    )
    p = OpenAITranslationProvider(api_key="sk-test", base_url="https://api.openai.com/v1", model="gpt-4o-mini")
    out = p.translate_detailed(
        "季度收入增长。",
        source_lang="en",
        target_lang="zh-CN",
        segment_id="seg-x",
        applied_glossary_entry_ids=[],
        glossary_constraints=None,
    )
    assert out.result_source == TranslationResultSource.INVALID_LIVE_OUTPUT
    assert out.target_text == "[zh-CN]季度收入增长。"
    assert out.provider_error_kind == "invalid_live_script"
    assert out.provider_error_message and "script validation" in out.provider_error_message


def test_openai_en_target_invalidates_predominantly_chinese_model_output(monkeypatch: pytest.MonkeyPatch) -> None:
    """Echo source / wrong script: Chinese body for English target → mock + invalid_live_output."""

    def _fake_post(**_kwargs: object) -> str:
        return "[en]收入增长显著。"

    monkeypatch.setattr(
        "app.translation_intel_core.services.translation_providers.post_chat_completion",
        _fake_post,
    )
    p = OpenAITranslationProvider(api_key="sk-test", base_url="https://api.openai.com/v1", model="gpt-4o-mini")
    out = p.translate_detailed(
        "Revenue grew sharply.",
        source_lang="zh",
        target_lang="en-US",
        segment_id="seg-y",
        applied_glossary_entry_ids=[],
        glossary_constraints=None,
    )
    assert out.result_source == TranslationResultSource.INVALID_LIVE_OUTPUT
    assert out.target_text == "[en-US]Revenue grew sharply."
    assert out.provider_error_kind == "invalid_live_script"


def test_classify_openai_translation_failure_http_and_redaction() -> None:
    kind, msg = classify_openai_translation_failure(
        RuntimeError(
            'OpenAI HTTP 401: {"error":"x"} token was Bearer sk-abcdefghijklmnopqrstuvwxyzplease'
        )
    )
    assert kind == "authentication_error"
    assert "sk-abc" not in msg
    assert "Bearer <redacted>" in msg

    k404, _ = classify_openai_translation_failure(
        RuntimeError('OpenAI HTTP 404: The model `gpt-missing` does not exist')
    )
    assert k404 == "model_not_found"

    k400, _ = classify_openai_translation_failure(RuntimeError("OpenAI HTTP 400: bad request"))
    assert k400 == "malformed_request"

    k429, _ = classify_openai_translation_failure(RuntimeError("OpenAI HTTP 429: rate limited"))
    assert k429 == "rate_limit"

    k5, _ = classify_openai_translation_failure(RuntimeError("OpenAI HTTP 503: unavailable"))
    assert k5 == "server_error"


def test_openai_fallback_logs_in_development_only(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    from app.config import settings

    monkeypatch.setattr(settings, "environment", "development", raising=False)

    def _boom(**_kwargs: object) -> str:
        raise RuntimeError("simulated outage")

    monkeypatch.setattr(
        "app.translation_intel_core.services.translation_providers.post_chat_completion",
        _boom,
    )
    p = OpenAITranslationProvider(api_key="sk-test", base_url="https://api.openai.com/v1", model="gpt-4o-mini")
    with caplog.at_level(logging.WARNING, logger="app.translation_intel_core.services.translation_providers"):
        p.translate_detailed(
            "x",
            source_lang="en",
            target_lang="zh",
            segment_id="seg-log",
            applied_glossary_entry_ids=[],
            glossary_constraints=None,
        )
    assert any("falling back to mock" in r.message for r in caplog.records)

    monkeypatch.setattr(settings, "environment", "production", raising=False)
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="app.translation_intel_core.services.translation_providers"):
        p.translate_detailed(
            "x",
            source_lang="en",
            target_lang="zh",
            segment_id="seg-log2",
            applied_glossary_entry_ids=[],
            glossary_constraints=None,
        )
    assert not caplog.records


def test_live_openai_output_fails_target_script_heuristics() -> None:
    assert live_openai_output_fails_target_script("收入增长显著。", "en") is True
    assert live_openai_output_fails_target_script("Revenue rose materially.", "zh-CN") is True
    assert live_openai_output_fails_target_script("OK", "en") is False
    assert live_openai_output_fails_target_script("收入增长显著。", "de") is False
