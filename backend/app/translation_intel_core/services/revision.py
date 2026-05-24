"""Targeted post-editing after QA (glossary-safe replaces + light style; no numeric edits).

TODO: Replace heuristics with constrained LLM revision and persist revision runs in PostgreSQL.
"""

from __future__ import annotations

import re

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository, _SegmentRevisionRow
from app.shared.contracts import (
    QASegmentStatus,
    RevisionRunRead,
    RevisionSummaryRead,
    SegmentRevisionRead,
    TranslationGenerationMode,
)


def _style_normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _safe_glossary_replace(text: str, source_term: str, preferred: str) -> tuple[str, int]:
    """Replace source_term with preferred_target without touching digit-only tokens or numeric adjacency."""
    st = source_term.strip()
    pref = preferred.strip()
    if not st or not pref:
        return text, 0
    if st.isdigit():
        return text, 0
    pattern = re.compile(r"(?<!\d)" + re.escape(st) + r"(?!\d)", re.IGNORECASE)
    return pattern.subn(pref, text)


def _revise_one_segment(
    repo: MemoryOperationsRepository,
    segment_id: str,
) -> SegmentRevisionRead:
    trans = repo.translation_get_for_segment(segment_id)
    if trans is None:
        raise OperationsError(
            status_code=404,
            code="translation_not_found_for_revision",
            message=segment_id,
        )

    qa = repo.qa_get_for_segment(segment_id)
    if qa is None:
        raise OperationsError(status_code=404, code="qa_not_found_for_revision", message=segment_id)

    matches = repo.glossary_get_matches_for_segment(segment_id)
    original = trans.target_text
    actions: list[str] = []
    notes: list[str] = []

    if qa.status == QASegmentStatus.HIGH_RISK:
        return SegmentRevisionRead(
            segment_id=segment_id,
            revised_translation=original,
            revision_applied=False,
            revision_actions=["skipped_high_risk_qa"],
            revision_notes=[
                "No automatic revision for high-risk numeric/percent QA; human review routing not implemented yet.",
            ],
        )

    text = original
    for m in sorted(matches, key=lambda x: len(x.source_term), reverse=True):
        pref = m.preferred_target.strip()
        if not pref:
            continue
        if pref.lower() in text.lower():
            continue
        new_text, n = _safe_glossary_replace(text, m.source_term, pref)
        if n > 0:
            text = new_text
            actions.append(f"glossary_replace:{m.glossary_entry_id}")

    if trans.generation_mode == TranslationGenerationMode.MODEL_GENERATED:
        smoothed = _style_normalize_whitespace(text)
        if smoothed != text:
            text = smoothed
            actions.append("style_normalize_whitespace")

    applied = text != original
    return SegmentRevisionRead(
        segment_id=segment_id,
        revised_translation=text,
        revision_applied=applied,
        revision_actions=actions,
        revision_notes=notes,
    )


def _read_to_row(r: SegmentRevisionRead) -> _SegmentRevisionRow:
    return _SegmentRevisionRow(
        segment_id=r.segment_id,
        revised_translation=r.revised_translation,
        revision_applied=r.revision_applied,
        revision_actions=list(r.revision_actions),
        revision_notes=list(r.revision_notes),
    )


def _build_revision_run_read(repo: MemoryOperationsRepository, job_id: str) -> RevisionRunRead:
    seg_ids = repo.intel_list_segment_ids_for_job(job_id)
    segments: list[SegmentRevisionRead] = []
    for sid in seg_ids:
        r = repo.revision_get_for_segment(sid)
        if r is not None:
            segments.append(r)
    return RevisionRunRead(translation_job_id=job_id, segments=segments)


def run_revision(repo: MemoryOperationsRepository, translation_job_id: str) -> RevisionRunRead:
    job = repo.get_translation_job_by_id(translation_job_id)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    if repo.revision_is_job_complete(translation_job_id):
        return _build_revision_run_read(repo, translation_job_id)

    seg_ids = repo.intel_list_segment_ids_for_job(translation_job_id)
    if not seg_ids:
        raise OperationsError(
            status_code=400,
            code="no_segments_for_revision",
            message="No parsed segments exist for this job.",
        )

    if not repo.translation_is_generation_complete(translation_job_id):
        raise OperationsError(
            status_code=404,
            code="translation_generation_not_run",
            message="Run POST /translation/jobs/{id}/generate before revise.",
        )

    if not repo.qa_is_job_complete(translation_job_id):
        raise OperationsError(
            status_code=404,
            code="qa_not_run",
            message="Run POST /translation/jobs/{id}/qa before revise.",
        )

    for sid in seg_ids:
        read = _revise_one_segment(repo, sid)
        repo.revision_store_for_segment(sid, _read_to_row(read))

    repo.revision_mark_job_complete(translation_job_id)
    return _build_revision_run_read(repo, translation_job_id)


def get_segment_revision(repo: MemoryOperationsRepository, segment_id: str) -> SegmentRevisionRead:
    seg = repo.intel_get_segment(segment_id)
    if seg is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    jid = repo.intel_segment_translation_job_id(segment_id)
    if jid is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    if not repo.revision_is_job_complete(jid):
        raise OperationsError(
            status_code=404,
            code="revision_not_run",
            message="Run POST /translation/jobs/{id}/revise first.",
        )

    r = repo.revision_get_for_segment(segment_id)
    if r is None:
        raise OperationsError(status_code=404, code="revision_not_run", message=segment_id)
    return r


def get_revision_summary(repo: MemoryOperationsRepository, translation_job_id: str) -> RevisionSummaryRead:
    if repo.get_translation_job_by_id(translation_job_id) is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    if not repo.revision_is_job_complete(translation_job_id):
        raise OperationsError(
            status_code=404,
            code="revision_not_run",
            message="Run POST /translation/jobs/{id}/revise first.",
        )

    seg_ids = repo.intel_list_segment_ids_for_job(translation_job_id)
    segment_count = len(seg_ids)
    revised_count = 0
    unchanged_count = 0
    glossary_fixed_count = 0
    high_risk_left_untouched_count = 0

    for sid in seg_ids:
        rev = repo.revision_get_for_segment(sid)
        qa = repo.qa_get_for_segment(sid)
        if rev is None:
            continue
        if rev.revision_applied:
            revised_count += 1
        else:
            unchanged_count += 1
        if any(a.startswith("glossary_replace:") for a in rev.revision_actions):
            glossary_fixed_count += 1
        if qa is not None and qa.status == QASegmentStatus.HIGH_RISK:
            high_risk_left_untouched_count += 1

    return RevisionSummaryRead(
        translation_job_id=translation_job_id,
        segment_count=segment_count,
        revised_count=revised_count,
        unchanged_count=unchanged_count,
        glossary_fixed_count=glossary_fixed_count,
        high_risk_left_untouched_count=high_risk_left_untouched_count,
    )
