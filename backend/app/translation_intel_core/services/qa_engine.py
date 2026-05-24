"""Deterministic QA v1 over segment translations (glossary, numbers, heuristics).

TODO: Add embedding-based semantic QA, forbidden-term detection, and style rules.
TODO: Persist QA runs and findings in PostgreSQL with audit trail.
"""

from __future__ import annotations

import re
from collections import Counter

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository, _SegmentQARow
from app.shared.contracts import GlossaryMatchRead, QARunRead, QASegmentStatus, QASummaryRead, SegmentQARead

_PERCENT_TOKEN_RE = re.compile(r'(\d+(?:[.,]\d+)?)\s*%')
_PLAIN_NUMBER_RE = re.compile(r'\d+(?:[.,]\d+)*')


def _parse_number_token(s: str) -> float:
    return float(s.replace(',', '').replace(' ', ''))


def _percent_values(text: str) -> list[float]:
    return [_parse_number_token(m.group(1)) for m in _PERCENT_TOKEN_RE.finditer(text)]


def _strip_percent_spans(text: str) -> str:
    return _PERCENT_TOKEN_RE.sub(' ', text)


def _plain_number_values(text: str) -> list[float]:
    """Numeric tokens excluding those written only as part of `N%` patterns."""
    body = _strip_percent_spans(text)
    out: list[float] = []
    for m in _PLAIN_NUMBER_RE.finditer(body):
        try:
            out.append(_parse_number_token(m.group(0)))
        except ValueError:
            continue
    return out


def _counter_equal(a: list[float], b: list[float]) -> bool:
    return Counter(a) == Counter(b)


def _number_mismatch(source_text: str, target_text: str) -> bool:
    return not _counter_equal(_plain_number_values(source_text), _plain_number_values(target_text))


def _percent_mismatch(source_text: str, target_text: str) -> bool:
    return not _counter_equal(_percent_values(source_text), _percent_values(target_text))


def _glossary_violation_count(matches: list[GlossaryMatchRead], target_text: str) -> int:
    """If glossary rows exist, preferred targets should appear as substrings in the translation."""
    if not matches:
        return 0
    tl = target_text.lower()
    violations = 0
    for m in matches:
        pref = m.preferred_target.strip()
        if not pref:
            continue
        if pref.lower() not in tl:
            violations += 1
    return violations


def _omission_risk_heuristic(
    source_text: str,
    target_text: str,
    *,
    number_mismatch: bool,
    percent_mismatch: bool,
) -> bool:
    """Length / token ratio signals possible dropped content (when numerics already agree)."""
    if number_mismatch or percent_mismatch:
        return False
    src = source_text.strip()
    tgt = target_text.strip()
    if not src:
        return False
    src_len = len(src)
    tgt_len = len(tgt)
    src_words = len(src.split())
    tgt_words = len(tgt.split())
    if src_len >= 30 and tgt_len / src_len < 0.28:
        return True
    if src_words >= 8 and tgt_words / max(src_words, 1) < 0.38:
        return True
    return False


def _format_risk_placeholder() -> bool:
    """Reserved for table / markup parity checks; v1 keeps this false."""
    return False


def _derive_status(
    glossary_violation_count: int,
    number_mismatch: bool,
    percent_mismatch: bool,
    omission_risk: bool,
) -> QASegmentStatus:
    if number_mismatch or percent_mismatch:
        return QASegmentStatus.HIGH_RISK
    if glossary_violation_count > 0 or omission_risk:
        return QASegmentStatus.REVIEW
    return QASegmentStatus.PASS


def _qa_for_segment(
    repo: MemoryOperationsRepository,
    segment_id: str,
) -> SegmentQARead:
    seg = repo.intel_get_segment(segment_id)
    if seg is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    trans = repo.translation_get_for_segment(segment_id)
    if trans is None:
        raise OperationsError(
            status_code=404,
            code="translation_not_found_for_qa",
            message=segment_id,
        )

    source_text = seg.text
    target_text = trans.target_text
    matches = repo.glossary_get_matches_for_segment(segment_id)

    gv = _glossary_violation_count(matches, target_text)
    num_m = _number_mismatch(source_text, target_text)
    pct_m = _percent_mismatch(source_text, target_text)
    omission = _omission_risk_heuristic(
        source_text,
        target_text,
        number_mismatch=num_m,
        percent_mismatch=pct_m,
    )
    fmt = _format_risk_placeholder()
    status = _derive_status(gv, num_m, pct_m, omission)

    return SegmentQARead(
        segment_id=segment_id,
        glossary_violation_count=gv,
        number_mismatch=num_m,
        percent_mismatch=pct_m,
        omission_risk=omission,
        format_risk=fmt,
        status=status,
    )


def _read_to_row(r: SegmentQARead) -> _SegmentQARow:
    return _SegmentQARow(
        segment_id=r.segment_id,
        glossary_violation_count=r.glossary_violation_count,
        number_mismatch=r.number_mismatch,
        percent_mismatch=r.percent_mismatch,
        omission_risk=r.omission_risk,
        format_risk=r.format_risk,
        status=r.status,
    )


def _build_qa_run_read(repo: MemoryOperationsRepository, job_id: str) -> QARunRead:
    seg_ids = repo.intel_list_segment_ids_for_job(job_id)
    segments: list[SegmentQARead] = []
    for sid in seg_ids:
        q = repo.qa_get_for_segment(sid)
        if q is not None:
            segments.append(q)
    return QARunRead(translation_job_id=job_id, segments=segments)


def run_qa(repo: MemoryOperationsRepository, translation_job_id: str) -> QARunRead:
    job = repo.get_translation_job_by_id(translation_job_id)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    if repo.qa_is_job_complete(translation_job_id):
        return _build_qa_run_read(repo, translation_job_id)

    if not repo.translation_is_generation_complete(translation_job_id):
        raise OperationsError(
            status_code=404,
            code="translation_generation_not_run",
            message="Run POST /translation/jobs/{id}/generate before QA.",
        )

    seg_ids = repo.intel_list_segment_ids_for_job(translation_job_id)
    if not seg_ids:
        raise OperationsError(
            status_code=400,
            code="no_segments_for_qa",
            message="No parsed segments exist for this job.",
        )

    for sid in seg_ids:
        read = _qa_for_segment(repo, sid)
        repo.qa_store_for_segment(sid, _read_to_row(read))

    repo.qa_mark_job_complete(translation_job_id)
    return _build_qa_run_read(repo, translation_job_id)


def get_segment_qa(repo: MemoryOperationsRepository, segment_id: str) -> SegmentQARead:
    seg = repo.intel_get_segment(segment_id)
    if seg is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    jid = repo.intel_segment_translation_job_id(segment_id)
    if jid is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    if not repo.qa_is_job_complete(jid):
        raise OperationsError(
            status_code=404,
            code="qa_not_run",
            message="Run POST /translation/jobs/{id}/qa first.",
        )

    q = repo.qa_get_for_segment(segment_id)
    if q is None:
        raise OperationsError(status_code=404, code="qa_not_run", message=segment_id)
    return q


def get_qa_summary(repo: MemoryOperationsRepository, translation_job_id: str) -> QASummaryRead:
    if repo.get_translation_job_by_id(translation_job_id) is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    if not repo.qa_is_job_complete(translation_job_id):
        raise OperationsError(
            status_code=404,
            code="qa_not_run",
            message="Run POST /translation/jobs/{id}/qa first.",
        )

    seg_ids = repo.intel_list_segment_ids_for_job(translation_job_id)
    segment_count = len(seg_ids)
    checked_count = 0
    glossary_violation_total = 0
    number_mismatch_count = 0
    percent_mismatch_count = 0
    omission_risk_count = 0
    pass_count = 0
    review_count = 0
    high_risk_count = 0

    for sid in seg_ids:
        q = repo.qa_get_for_segment(sid)
        if q is None:
            continue
        checked_count += 1
        glossary_violation_total += q.glossary_violation_count
        if q.number_mismatch:
            number_mismatch_count += 1
        if q.percent_mismatch:
            percent_mismatch_count += 1
        if q.omission_risk:
            omission_risk_count += 1
        if q.status == QASegmentStatus.PASS:
            pass_count += 1
        elif q.status == QASegmentStatus.REVIEW:
            review_count += 1
        elif q.status == QASegmentStatus.HIGH_RISK:
            high_risk_count += 1

    return QASummaryRead(
        translation_job_id=translation_job_id,
        segment_count=segment_count,
        checked_count=checked_count,
        glossary_violation_count=glossary_violation_total,
        number_mismatch_count=number_mismatch_count,
        percent_mismatch_count=percent_mismatch_count,
        omission_risk_count=omission_risk_count,
        pass_count=pass_count,
        review_count=review_count,
        high_risk_count=high_risk_count,
    )
