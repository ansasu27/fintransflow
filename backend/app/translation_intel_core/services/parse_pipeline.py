"""Parse pipeline: translation job -> documents -> sections -> segments.

TODO: Stream binary payloads from object storage into PDF/DOCX parsers.
TODO: Persist parse graph in PostgreSQL with idempotency keys per job.
"""

from __future__ import annotations

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.contracts import (
    IntelParseResult,
    IntelParseSummaryRead,
    IntelSectionRead,
    IntelSegmentRead,
    TranslationJobRead,
)
from app.shared.intake_metadata import strip_intake_metadata_block
from app.translation_intel_core.parsing import (
    infer_is_table,
    split_sections_heuristic,
    split_segments_by_blank_lines,
)


def _quote_request_text_for_project(repo: MemoryOperationsRepository, project_id: str) -> str:
    p = repo.get_project(project_id)
    if not p:
        return ""
    q = repo.get_quote(p.quote_id)
    if not q:
        return ""
    qr = repo.get_quote_request(q.quote_request_id)
    if not qr:
        return ""
    return strip_intake_metadata_block(qr.document_text)


def _build_documents_spec(
    repo: MemoryOperationsRepository,
    job: TranslationJobRead,
) -> list[dict]:
    """Produce serializable tree for `intel_commit_parse_tree` (mock content)."""
    quote_text = _quote_request_text_for_project(repo, job.project_id)
    files = repo.list_project_files(job.project_id)
    specs: list[dict] = []

    if files:
        for f in files:
            body = (
                f"{quote_text}\n\n---\n"
                f"TODO: Replace with extracted text from object storage for `{f.file_name}` "
                f"({f.mime_type}).\n"
            )
            specs.append(
                _document_spec_from_body(
                    title=f.file_name,
                    source_uri=None,
                    mock_text_source="project_file",
                    body=body,
                )
            )
    else:
        body = quote_text.strip() or (
            "TODO: No source text available. Register project files or ensure quote request "
            "contains reference text."
        )
        specs.append(
            _document_spec_from_body(
                title="Primary document",
                source_uri=None,
                mock_text_source="quote_request" if quote_text.strip() else "placeholder",
                body=body,
            )
        )

    return specs


def _document_spec_from_body(
    *,
    title: str,
    source_uri: str | None,
    mock_text_source: str,
    body: str,
) -> dict:
    section_blocks = split_sections_heuristic(body)
    sections_out: list[dict] = []
    seg_order = 0

    for block in section_blocks:
        raw_segments = split_segments_by_blank_lines(block.body)
        if not raw_segments:
            raw_segments = [block.body.strip()] if block.body.strip() else ["(empty segment)"]

        segments_out: list[dict] = []
        for t in raw_segments:
            segments_out.append(
                {
                    "text": t,
                    "segment_order": seg_order,
                    "is_table": infer_is_table(t),
                    "ocr_confidence": None,
                }
            )
            seg_order += 1

        sections_out.append(
            {
                "heading": block.heading,
                "heading_level": _heading_level_hint(block.heading),
                "segments": segments_out,
            }
        )

    return {
        "title": title,
        "source_uri": source_uri,
        "mock_text_source": mock_text_source,
        "sections": sections_out,
    }


def _heading_level_hint(heading: str) -> int | None:
    s = heading.strip()
    n = 0
    for c in s:
        if c == "#":
            n += 1
        elif not c.isspace():
            break
    if n:
        return min(n, 3)
    if s.lower().startswith("chapter"):
        return 1
    if s.startswith("第") and "章" in s:
        return 1
    return 2


def parse_from_translation_job(
    repo: MemoryOperationsRepository,
    translation_job_id: str,
) -> IntelParseResult:
    job = repo.get_translation_job_by_id(translation_job_id)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    existing = repo.intel_list_documents_for_job(translation_job_id)
    if existing:
        return IntelParseResult(translation_job=job, documents=existing)

    specs = _build_documents_spec(repo, job)
    docs = repo.intel_commit_parse_tree(translation_job_id, job.project_id, specs)
    if not docs:
        raise OperationsError(
            status_code=500,
            code="parse_commit_failed",
            message="Could not persist parse tree (translation job missing).",
        )

    return IntelParseResult(translation_job=job, documents=docs)


def get_parse_summary(
    repo: MemoryOperationsRepository,
    translation_job_id: str,
) -> IntelParseSummaryRead:
    job = repo.get_translation_job_by_id(translation_job_id)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    docs = repo.intel_list_documents_for_job(translation_job_id)
    if not docs:
        raise OperationsError(
            status_code=404,
            code="parse_not_found",
            message="Run POST /translation/jobs/{id}/parse first.",
        )

    return IntelParseSummaryRead(
        translation_job=job,
        documents=docs,
        section_count=repo.intel_count_sections_for_job(translation_job_id),
        segment_count=repo.intel_count_segments_for_job(translation_job_id),
    )


def list_document_sections(
    repo: MemoryOperationsRepository,
    document_id: str,
) -> list[IntelSectionRead]:
    doc = repo.intel_get_document(document_id)
    if doc is None:
        raise OperationsError(status_code=404, code="document_not_found", message=document_id)

    return repo.intel_list_sections_for_document(document_id)


def list_document_segments(
    repo: MemoryOperationsRepository,
    document_id: str,
) -> list[IntelSegmentRead]:
    doc = repo.intel_get_document(document_id)
    if doc is None:
        raise OperationsError(status_code=404, code="document_not_found", message=document_id)

    return repo.intel_list_segments_for_document(document_id)
