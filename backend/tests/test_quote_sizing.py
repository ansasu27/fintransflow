"""Unit tests for quote billing volume (words vs CJK character-style units)."""

from app.shared.quote_sizing import billable_character_units, estimate_billing_units


def test_english_word_mode_whitespace_tokens() -> None:
    assert estimate_billing_units("hello world test", "en") == (3, "word")
    assert estimate_billing_units("  spaced   out  ", "en-US") == (2, "word")


def test_chinese_character_mode_counts_han_not_spaces() -> None:
    text = "你好世界测试内容"
    assert estimate_billing_units(text, "zh-CN") == (8, "character")
    assert estimate_billing_units(f"  {text}  \n", "zh") == (8, "character")


def test_mixed_chinese_english_business_text() -> None:
    text = "本公司本季度Revenue增长显著"
    assert billable_character_units(text) == 11  # 10 Han + 1 Latin token
    assert estimate_billing_units(text, "zh") == (11, "character")


def test_zh_source_latin_only_counts_latin_word_tokens() -> None:
    """Chinese-declared source still bills Latin copy sensibly (no per-letter inflation)."""
    assert estimate_billing_units("one two three four five", "zh") == (5, "character")


def test_predominantly_cjk_triggers_character_mode_even_for_en_locale() -> None:
    text = "你好" * 4
    assert estimate_billing_units(text, "en") == (8, "character")


def test_empty_text_zero_word_mode() -> None:
    assert estimate_billing_units("", "zh") == (0, "word")
    assert estimate_billing_units("   \n", "en") == (0, "word")
