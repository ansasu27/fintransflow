"""Quote sizing: word-based (English-like) vs character-based (Chinese / CJK-heavy) billing units."""

from __future__ import annotations

import re
from typing import Literal

UnitType = Literal["word", "character"]

# Latin / English-ish tokens (count as one billable unit each in character mode when mixed with CJK)
_LATIN_WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


def _estimate_word_count(text: str) -> int:
    """Whitespace-based word count."""
    stripped = text.strip()
    if not stripped:
        return 0
    return len(stripped.split())


def _codepoint_is_cjk_script(ch: str) -> bool:
    """Han, Hangul syllables, Hiragana, Katakana (common translation source scripts)."""
    if len(ch) != 1:
        return False
    o = ord(ch)
    # CJK Unified Ideographs + Extension A
    if 0x4E00 <= o <= 0x9FFF or 0x3400 <= o <= 0x4DBF:
        return True
    # Extension B–F (supplementary ideographs)
    if 0x20000 <= o <= 0x323AF:
        return True
    # Hiragana / Katakana
    if 0x3040 <= o <= 0x309F or 0x30A0 <= o <= 0x30FF:
        return True
    # Hangul syllables
    if 0xAC00 <= o <= 0xD7AF:
        return True
    return False


def count_meaningful_cjk_characters(text: str) -> int:
    """Count CJK script code points; ignores whitespace; does not use space tokenization."""
    return sum(1 for ch in text if not ch.isspace() and _codepoint_is_cjk_script(ch))


def is_source_lang_chinese(source_lang: str) -> bool:
    """True when the declared source language is Chinese (any common BCP 47 / macro tag)."""
    if not source_lang or not source_lang.strip():
        return False
    primary = source_lang.strip().split("-", 1)[0].split("_", 1)[0].lower()
    if primary in {"zh", "cmn", "yue", "wuu", "nan", "hak", "gan", "hsn"}:
        return True
    # zh-CN, zh_TW, etc. already handled via primary == zh
    return False


def is_predominantly_cjk(text: str, *, ratio_threshold: float = 0.28, min_cjk: int = 8) -> bool:
    """
    True when non-whitespace content is mostly CJK script (mixed business copy).

    Uses a ratio of CJK script characters to all non-whitespace characters, with a
    minimum CJK count to avoid classifying short snippets with a few characters as CJK-heavy.
    """
    non_space = sum(1 for ch in text if not ch.isspace())
    if non_space == 0:
        return False
    cjk = count_meaningful_cjk_characters(text)
    if cjk < min_cjk:
        return False
    return (cjk / non_space) >= ratio_threshold


def _latin_word_units(text: str) -> int:
    """Each Latin token counts as one unit alongside CJK in character billing mode."""
    return len(_LATIN_WORD.findall(text))


def billable_character_units(text: str) -> int:
    """
    Billable volume in character mode: meaningful CJK code points plus one unit per Latin word token.

    Latin tokens cover mixed business text (e.g. product codes, English headings) without
    inflating counts to per-letter granularity.
    """
    cjk = count_meaningful_cjk_characters(text)
    latin = _latin_word_units(text)
    return cjk + latin


def estimate_billing_units(text: str, source_lang: str) -> tuple[int, UnitType]:
    """
    Return (unit_count, unit_type).

    - Chinese source language or predominantly CJK body → character-style units.
    - Otherwise → whitespace word count.
    """
    stripped = text.strip()
    if not stripped:
        return 0, "word"

    use_characters = is_source_lang_chinese(source_lang) or is_predominantly_cjk(stripped)
    if use_characters:
        n = billable_character_units(stripped)
        return (n, "character")
    words = _estimate_word_count(stripped)
    return (words, "word")
