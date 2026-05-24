"""Deterministic QE routing after revision (pass / review / high_risk).

TODO: Replace rule-based risk_score with ML QE model; persist routing decisions in PostgreSQL.
TODO: Integrate human review queue when Operations Core exposes it.
"""

from __future__ import annotations

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository, _SegmentRoutingRow
from app.shared.contracts import (
    RoutingLabel,
    RoutingRunRead,
    RoutingSummaryRead,
    SegmentQARead,
    SegmentRevisionRead,
    SegmentRoutingRead,
)

# Simple v1 scores until ML scoring exists.
RISK_SCORE_PASS = 0.0
RISK_SCORE_REVIEW = 0.55
RISK_SCORE_HIGH_RISK = 1.0


def _route_one_segment(qa: SegmentQARead, rev: SegmentRevisionRead) -> SegmentRoutingRead:
    sid = qa.segment_id
    if rev.segment_id != sid:
        raise OperationsError(
            status_code=500,
            code="routing_segment_mismatch",
            message=f"QA segment {sid} vs revision segment {rev.segment_id}",
        )

    high_reasons: list[str] = []
    if qa.number_mismatch:
        high_reasons.append("number_mismatch")
    if qa.percent_mismatch:
        high_reasons.append("percent_mismatch")
    if "skipped_high_risk_qa" in rev.revision_actions:
        high_reasons.append("revision_skipped_high_risk_qa")

    if qa.number_mismatch or qa.percent_mismatch or "skipped_high_risk_qa" in rev.revision_actions:
        return SegmentRoutingRead(
            segment_id=sid,
            routing_label=RoutingLabel.HIGH_RISK,
            requires_human_review=True,
            routing_reasons=high_reasons,
            risk_score=RISK_SCORE_HIGH_RISK,
        )

    review_reasons: list[str] = []
    if qa.glossary_violation_count > 0:
        review_reasons.append("glossary_violations")
    if qa.omission_risk:
        review_reasons.append("omission_risk")
    if rev.revision_applied:
        review_reasons.append("revision_applied")

    if review_reasons:
        return SegmentRoutingRead(
            segment_id=sid,
            routing_label=RoutingLabel.REVIEW,
            requires_human_review=True,
            routing_reasons=review_reasons,
            risk_score=RISK_SCORE_REVIEW,
        )

    return SegmentRoutingRead(
        segment_id=sid,
        routing_label=RoutingLabel.PASS,
        requires_human_review=False,
        routing_reasons=[],
        risk_score=RISK_SCORE_PASS,
    )


def _read_to_row(r: SegmentRoutingRead) -> _SegmentRoutingRow:
    return _SegmentRoutingRow(
        segment_id=r.segment_id,
        routing_label=r.routing_label,
        requires_human_review=r.requires_human_review,
        routing_reasons=list(r.routing_reasons),
        risk_score=r.risk_score,
    )


def _build_routing_run_read(repo: MemoryOperationsRepository, job_id: str) -> RoutingRunRead:
    seg_ids = repo.intel_list_segment_ids_for_job(job_id)
    segments: list[SegmentRoutingRead] = []
    for sid in seg_ids:
        r = repo.routing_get_for_segment(sid)
        if r is not None:
            segments.append(r)
    return RoutingRunRead(translation_job_id=job_id, segments=segments)


def run_routing(repo: MemoryOperationsRepository, translation_job_id: str) -> RoutingRunRead:
    job = repo.get_translation_job_by_id(translation_job_id)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    if repo.routing_is_job_complete(translation_job_id):
        return _build_routing_run_read(repo, translation_job_id)

    seg_ids = repo.intel_list_segment_ids_for_job(translation_job_id)
    if not seg_ids:
        raise OperationsError(
            status_code=400,
            code="no_segments_for_routing",
            message="No parsed segments exist for this job.",
        )

    if not repo.translation_is_generation_complete(translation_job_id):
        raise OperationsError(
            status_code=404,
            code="translation_generation_not_run",
            message="Run POST /translation/jobs/{id}/generate before route.",
        )

    if not repo.qa_is_job_complete(translation_job_id):
        raise OperationsError(
            status_code=404,
            code="qa_not_run",
            message="Run POST /translation/jobs/{id}/qa before route.",
        )

    if not repo.revision_is_job_complete(translation_job_id):
        raise OperationsError(
            status_code=404,
            code="revision_not_run",
            message="Run POST /translation/jobs/{id}/revise before route.",
        )

    for sid in seg_ids:
        qa = repo.qa_get_for_segment(sid)
        rev = repo.revision_get_for_segment(sid)
        if qa is None or rev is None:
            raise OperationsError(
                status_code=500,
                code="routing_incomplete_inputs",
                message=f"Missing QA or revision for segment {sid}.",
            )
        read = _route_one_segment(qa, rev)
        repo.routing_store_for_segment(sid, _read_to_row(read))

    repo.routing_mark_job_complete(translation_job_id)
    return _build_routing_run_read(repo, translation_job_id)


def get_segment_routing(repo: MemoryOperationsRepository, segment_id: str) -> SegmentRoutingRead:
    seg = repo.intel_get_segment(segment_id)
    if seg is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    jid = repo.intel_segment_translation_job_id(segment_id)
    if jid is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    if not repo.routing_is_job_complete(jid):
        raise OperationsError(
            status_code=404,
            code="routing_not_run",
            message="Run POST /translation/jobs/{id}/route first.",
        )

    r = repo.routing_get_for_segment(segment_id)
    if r is None:
        raise OperationsError(status_code=404, code="routing_not_run", message=segment_id)
    return r


def get_routing_summary(repo: MemoryOperationsRepository, translation_job_id: str) -> RoutingSummaryRead:
    if repo.get_translation_job_by_id(translation_job_id) is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    if not repo.routing_is_job_complete(translation_job_id):
        raise OperationsError(
            status_code=404,
            code="routing_not_run",
            message="Run POST /translation/jobs/{id}/route first.",
        )

    seg_ids = repo.intel_list_segment_ids_for_job(translation_job_id)
    segment_count = len(seg_ids)
    pass_count = 0
    review_count = 0
    high_risk_count = 0
    human_review_required_count = 0

    for sid in seg_ids:
        r = repo.routing_get_for_segment(sid)
        if r is None:
            continue
        if r.routing_label == RoutingLabel.PASS:
            pass_count += 1
        elif r.routing_label == RoutingLabel.REVIEW:
            review_count += 1
        elif r.routing_label == RoutingLabel.HIGH_RISK:
            high_risk_count += 1
        if r.requires_human_review:
            human_review_required_count += 1

    return RoutingSummaryRead(
        translation_job_id=translation_job_id,
        segment_count=segment_count,
        pass_count=pass_count,
        review_count=review_count,
        high_risk_count=high_risk_count,
        human_review_required_count=human_review_required_count,
    )
