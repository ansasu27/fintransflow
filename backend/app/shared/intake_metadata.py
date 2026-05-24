"""FinTransFlow client intake metadata embedded in `QuoteRequestRead.document_text`.

The prototype stores a JSON metadata prefix so the operations console can render intake fields.
That prefix must never flow into translation-intel parse / segments / TM / MT / QA / review.

Markers are kept in sync with `frontend/src/lib/quoteIntakeMeta.ts`.
"""

from __future__ import annotations

INTAKE_META_START = "<<FINTRANSFLOW_INTAKE>>\n"
INTAKE_META_END = "\n<<END_FINTRANSFLOW_INTAKE>>\n\n"


def has_intake_metadata_block(document_text: str) -> bool:
    return bool(document_text) and document_text.startswith(INTAKE_META_START) and INTAKE_META_END in document_text


def strip_intake_metadata_block(document_text: str) -> str:
    """Return `document_text` with the intake metadata prefix removed, if present and well-formed."""
    if not document_text:
        return document_text
    if not document_text.startswith(INTAKE_META_START):
        return document_text
    end_idx = document_text.find(INTAKE_META_END)
    if end_idx == -1:
        return document_text
    return document_text[end_idx + len(INTAKE_META_END) :]
