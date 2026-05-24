"""Pure parsing helpers for the Translation Intelligence parse pipeline.

TODO: Replace with real PDF/DOCX extractors (pypdf, python-docx) and layout-aware segmenters.
TODO: Wire OCR confidence from Translation Intel OCR routing service.
"""

from __future__ import annotations

import re
from typing import NamedTuple


class SectionBlock(NamedTuple):
    heading: str
    body: str


_HEADING_LINE = re.compile(
    r"^\s*(Chapter\s+\d+|[第][一二三四五六七八九十百千]+章|#{1,3}\s+\S+|\d+\.\s+[A-Z].{3,})\s*$",
    re.IGNORECASE,
)


def split_sections_heuristic(source_text: str) -> list[SectionBlock]:
    """
    Split annual-report-like text into sections using simple heading heuristics.

    If no heading lines match, returns a single section with heading "Main content".
    """
    text = source_text.strip()
    if not text:
        return [SectionBlock(heading="Main content", body="")]

    lines = text.splitlines()
    sections: list[SectionBlock] = []
    current_heading: str | None = None
    current_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if stripped and _HEADING_LINE.match(stripped):
            if current_lines:
                body = "\n".join(current_lines).strip()
                sections.append(SectionBlock(current_heading or "Main content", body))
                current_lines = []
            current_heading = stripped
        else:
            current_lines.append(line)

    if current_lines or current_heading is not None:
        body = "\n".join(current_lines).strip()
        sections.append(SectionBlock(current_heading or "Main content", body))

    if not sections:
        return [SectionBlock(heading="Main content", body=text)]

    return sections


def split_segments_by_blank_lines(block_text: str) -> list[str]:
    """Split a section body into segments on blank-line boundaries; preserve order."""
    if not block_text.strip():
        return []
    parts = re.split(r"\n\s*\n+", block_text.strip())
    return [p.strip() for p in parts if p.strip()]


def infer_is_table(segment_text: str) -> bool:
    """Very rough table detection (tabs / many pipes)."""
    if "\t" in segment_text and segment_text.count("\t") >= 2:
        return True
    return segment_text.count("|") >= 4
