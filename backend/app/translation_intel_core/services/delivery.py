"""Delivery preview and project delivered transition (text-only; binary export later).

TODO: Generate DOCX/PDF packages from ordered segments and object storage URIs.
TODO: Persist delivery records and customer download tokens in PostgreSQL.
"""

from __future__ import annotations

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.operations_core.services import projects as projects_service
from app.shared.contracts import (
    DeliverTranslationJobRead,
    DeliveryPreviewRead,
    DeliveryPreviewSegmentRead,
    ProjectDeliveryStatusRead,
    ProjectWorkflowStatus,
    TranslationJobRead,
    TranslationJobStatus,
)


def get_delivery_preview(
    repo: MemoryOperationsRepository,
    translation_job_id: str,
) -> DeliveryPreviewRead:
    job = repo.get_translation_job_by_id(translation_job_id)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    if job.status != TranslationJobStatus.COMPLETED:
        raise OperationsError(
            status_code=400,
            code="translation_job_not_finalized",
            message="Complete POST /translation/jobs/{id}/finalize before delivery preview.",
        )

    project = repo.get_project(job.project_id)
    if project is None:
        raise OperationsError(status_code=404, code="project_not_found", message=job.project_id)

    seg_ids = repo.intel_list_segment_ids_for_job(translation_job_id)
    if not seg_ids:
        raise OperationsError(
            status_code=400,
            code="no_segments_for_delivery",
            message="No segments exist for this translation job.",
        )

    segments: list[DeliveryPreviewSegmentRead] = []
    for i, sid in enumerate(seg_ids):
        text = repo.final_snapshot_get(sid)
        if text is None:
            raise OperationsError(
                status_code=400,
                code="delivery_preview_incomplete",
                message="Final segment snapshots missing; run finalize again or repair pipeline state.",
            )
        segments.append(
            DeliveryPreviewSegmentRead(
                segment_id=sid,
                order_index=i,
                final_translation=text,
            )
        )

    ready_for_delivery = (
        project.status == ProjectWorkflowStatus.READY_FOR_DELIVERY
        and job.status == TranslationJobStatus.COMPLETED
    )

    return DeliveryPreviewRead(
        translation_job_id=translation_job_id,
        ready_for_delivery=ready_for_delivery,
        segments=segments,
    )


def deliver_translation_job(
    repo: MemoryOperationsRepository,
    translation_job_id: str,
) -> DeliverTranslationJobRead:
    job = repo.get_translation_job_by_id(translation_job_id)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    project = repo.get_project(job.project_id)
    if project is None:
        raise OperationsError(status_code=404, code="project_not_found", message=job.project_id)

    if project.status in (ProjectWorkflowStatus.DELIVERED, ProjectWorkflowStatus.CLOSED):
        return DeliverTranslationJobRead(translation_job=job, project=project)

    if job.status != TranslationJobStatus.COMPLETED:
        raise OperationsError(
            status_code=400,
            code="translation_job_not_finalized",
            message="Translation job must be completed before delivery.",
        )

    if project.status != ProjectWorkflowStatus.READY_FOR_DELIVERY:
        raise OperationsError(
            status_code=400,
            code="delivery_prerequisites_not_met",
            message="Project must be ready_for_delivery before marking delivered.",
        )

    updated_project = projects_service.update_project_status(
        repo,
        project.id,
        ProjectWorkflowStatus.DELIVERED,
    )
    final_job = repo.get_translation_job_by_id(translation_job_id)
    if final_job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    return DeliverTranslationJobRead(translation_job=final_job, project=updated_project)


def get_project_delivery_status(
    repo: MemoryOperationsRepository,
    project_id: str,
) -> ProjectDeliveryStatusRead:
    project = repo.get_project(project_id)
    if project is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)

    tj: TranslationJobRead | None = repo.peek_translation_job(project_id)
    tj_status = tj.status if tj else None

    ready = False
    if tj is not None and tj.status == TranslationJobStatus.COMPLETED:
        ready = project.status == ProjectWorkflowStatus.READY_FOR_DELIVERY

    delivered = project.status in (
        ProjectWorkflowStatus.DELIVERED,
        ProjectWorkflowStatus.CLOSED,
    )

    return ProjectDeliveryStatusRead(
        project_id=project.id,
        project_status=project.status,
        translation_job_status=tj_status,
        ready_for_delivery=ready,
        delivered=delivered,
    )
