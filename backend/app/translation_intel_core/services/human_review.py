"""Human review queue, per-segment submissions, and translation job finalization.

TODO: Persist reviewer identity, audit log, and integrate UI / assignment.
TODO: Replace in-memory submissions with PostgreSQL and optimistic locking.
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository, _SegmentReviewSubmissionRow
from app.operations_core.services import projects as projects_service
from app.shared.contracts import (
    FinalizeTranslationJobRead,
    ProjectWorkflowStatus,
    ReviewQueueItemRead,
    ReviewQueueRead,
    ReviewSummaryRead,
    RoutingLabel,
    SegmentFinalRead,
    SegmentReviewSubmissionRead,
    SegmentReviewSubmit,
    TranslationJobStatus,
)


def _require_routing_complete(repo: MemoryOperationsRepository, job_id: str) -> None:
    if not repo.routing_is_job_complete(job_id):
        raise OperationsError(
            status_code=404,
            code="routing_not_run",
            message="Run POST /translation/jobs/{id}/route before using human review APIs.",
        )


def _requires_manual_review(label: RoutingLabel) -> bool:
    return label in (RoutingLabel.REVIEW, RoutingLabel.HIGH_RISK)


def get_review_queue(repo: MemoryOperationsRepository, translation_job_id: str) -> ReviewQueueRead:
    job = repo.get_translation_job_by_id(translation_job_id)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    _require_routing_complete(repo, translation_job_id)

    items: list[ReviewQueueItemRead] = []
    for sid in repo.intel_list_segment_ids_for_job(translation_job_id):
        route = repo.routing_get_for_segment(sid)
        if route is None:
            continue
        if not _requires_manual_review(route.routing_label):
            continue
        seg = repo.intel_get_segment(sid)
        rev = repo.revision_get_for_segment(sid)
        if seg is None or rev is None:
            continue
        items.append(
            ReviewQueueItemRead(
                segment_id=sid,
                source_text=seg.text,
                routing_label=route.routing_label,
                revised_translation=rev.revised_translation,
                routing_reasons=list(route.routing_reasons),
                risk_score=route.risk_score,
            )
        )

    return ReviewQueueRead(translation_job_id=translation_job_id, items=items)


def submit_segment_review(
    repo: MemoryOperationsRepository,
    segment_id: str,
    payload: SegmentReviewSubmit,
) -> SegmentReviewSubmissionRead:
    seg = repo.intel_get_segment(segment_id)
    if seg is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    jid = repo.intel_segment_translation_job_id(segment_id)
    if jid is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    _require_routing_complete(repo, jid)

    route = repo.routing_get_for_segment(segment_id)
    if route is None:
        raise OperationsError(status_code=404, code="routing_not_found_for_segment", message=segment_id)

    if not _requires_manual_review(route.routing_label):
        raise OperationsError(
            status_code=400,
            code="segment_not_in_review_queue",
            message="Only segments routed as review or high_risk accept manual submissions.",
        )

    now = datetime.now(timezone.utc)
    row = _SegmentReviewSubmissionRow(
        segment_id=segment_id,
        final_translation=payload.final_translation.strip(),
        review_notes=payload.review_notes.strip(),
        approved=payload.approved,
        reviewed_at=now,
    )
    repo.review_store_submission(segment_id, row)
    sub = repo.review_get_submission(segment_id)
    assert sub is not None
    return sub


def get_segment_final(repo: MemoryOperationsRepository, segment_id: str) -> SegmentFinalRead:
    seg = repo.intel_get_segment(segment_id)
    if seg is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    jid = repo.intel_segment_translation_job_id(segment_id)
    if jid is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    _require_routing_complete(repo, jid)

    job = repo.get_translation_job_by_id(jid)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=jid)

    snap = repo.final_snapshot_get(segment_id)
    if snap is not None:
        finalized = job.status == TranslationJobStatus.COMPLETED
        return SegmentFinalRead(segment_id=segment_id, final_translation=snap, finalized=finalized)

    route = repo.routing_get_for_segment(segment_id)
    if route is None:
        raise OperationsError(status_code=404, code="routing_not_found_for_segment", message=segment_id)

    rev = repo.revision_get_for_segment(segment_id)
    if rev is None:
        raise OperationsError(status_code=404, code="revision_not_found_for_segment", message=segment_id)

    if not _requires_manual_review(route.routing_label):
        return SegmentFinalRead(
            segment_id=segment_id,
            final_translation=rev.revised_translation,
            finalized=False,
        )

    sub = repo.review_get_submission(segment_id)
    if sub is None:
        raise OperationsError(
            status_code=404,
            code="review_not_submitted",
            message="Submit POST /segments/{id}/review before reading final for this segment.",
        )

    return SegmentFinalRead(
        segment_id=segment_id,
        final_translation=sub.final_translation,
        finalized=False,
    )


def get_review_summary(repo: MemoryOperationsRepository, translation_job_id: str) -> ReviewSummaryRead:
    job = repo.get_translation_job_by_id(translation_job_id)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    _require_routing_complete(repo, translation_job_id)

    total_review_items = 0
    reviewed_count = 0
    approved_count = 0

    for sid in repo.intel_list_segment_ids_for_job(translation_job_id):
        route = repo.routing_get_for_segment(sid)
        if route is None:
            continue
        if not _requires_manual_review(route.routing_label):
            continue
        total_review_items += 1
        sub = repo.review_get_submission(sid)
        if sub is not None:
            reviewed_count += 1
            if sub.approved:
                approved_count += 1

    pending_count = total_review_items - reviewed_count

    return ReviewSummaryRead(
        translation_job_id=translation_job_id,
        total_review_items=total_review_items,
        pending_count=pending_count,
        reviewed_count=reviewed_count,
        approved_count=approved_count,
    )


def finalize_translation_job(
    repo: MemoryOperationsRepository,
    translation_job_id: str,
) -> FinalizeTranslationJobRead:
    job = repo.get_translation_job_by_id(translation_job_id)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    project = repo.get_project(job.project_id)
    if project is None:
        raise OperationsError(status_code=404, code="project_not_found", message=job.project_id)

    if job.status == TranslationJobStatus.COMPLETED:
        return FinalizeTranslationJobRead(translation_job=job, project=project)

    _require_routing_complete(repo, translation_job_id)

    seg_ids = repo.intel_list_segment_ids_for_job(translation_job_id)
    if not seg_ids:
        raise OperationsError(
            status_code=400,
            code="no_segments_to_finalize",
            message="No segments exist for this translation job.",
        )

    for sid in seg_ids:
        route = repo.routing_get_for_segment(sid)
        rev = repo.revision_get_for_segment(sid)
        if route is None or rev is None:
            raise OperationsError(
                status_code=500,
                code="finalize_incomplete_pipeline",
                message=f"Missing routing/revision for segment {sid}.",
            )
        if _requires_manual_review(route.routing_label):
            sub = repo.review_get_submission(sid)
            if sub is None:
                raise OperationsError(
                    status_code=400,
                    code="reviews_incomplete",
                    message="All review and high_risk segments must have submissions before finalize.",
                )
            repo.final_snapshot_store(sid, sub.final_translation)
        else:
            repo.final_snapshot_store(sid, rev.revised_translation)

    updated_job = repo.update_translation_job_status(translation_job_id, TranslationJobStatus.COMPLETED)
    if updated_job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    # Advance project toward delivery (single-step transitions enforced in projects service).
    p1 = project
    if p1.status == ProjectWorkflowStatus.IN_TRANSLATION:
        p1 = projects_service.update_project_status(
            repo,
            job.project_id,
            ProjectWorkflowStatus.IN_REVIEW,
        )
    if p1.status == ProjectWorkflowStatus.IN_REVIEW:
        p1 = projects_service.update_project_status(
            repo,
            job.project_id,
            ProjectWorkflowStatus.READY_FOR_DELIVERY,
        )

    final_project = repo.get_project(job.project_id)
    if final_project is None:
        raise OperationsError(status_code=404, code="project_not_found", message=job.project_id)

    return FinalizeTranslationJobRead(translation_job=updated_job, project=final_project)
