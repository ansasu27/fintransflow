"""Translation job orchestration (enqueue + status; execution lives in Translation Intelligence Core).

TODO: Publish domain events / queue messages to `translation_intel_core` workers (Redis/Rabbit).
TODO: Persist job rows in PostgreSQL with idempotency keys and worker lease fields.
"""

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.contracts import (
    PreprocessingJobStatus,
    ProjectWorkflowStatus,
    TranslationJobRead,
)


def get_translation_job(
    repo: MemoryOperationsRepository,
    project_id: str,
) -> TranslationJobRead:
    if repo.get_project(project_id) is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)
    job = repo.peek_translation_job(project_id)
    if job is None:
        raise OperationsError(
            status_code=404,
            code="translation_job_not_found",
            message="No translation job has been enqueued for this project.",
        )
    return job


def enqueue_translation(repo: MemoryOperationsRepository, project_id: str) -> TranslationJobRead:
    """
    Create a queued translation job when readiness checks pass.

    Idempotent: returns the existing job if one was already created for this project.
    On first success, advances project `ready_for_translation` -> `in_translation` (hand-off stub).
    """
    existing = repo.peek_translation_job(project_id)
    if existing is not None:
        return existing

    project = repo.get_project(project_id)
    if project is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)

    prep = repo.peek_preprocessing_job(project_id)
    if prep is None:
        raise OperationsError(
            status_code=400,
            code="preprocessing_job_missing",
            message="Preprocessing job must exist before enqueue.",
        )

    if prep.status == PreprocessingJobStatus.REVIEW_REQUIRED:
        raise OperationsError(
            status_code=400,
            code="review_block_unresolved",
            message="Resolve the OCR/review block before enqueueing translation.",
        )

    if project.status != ProjectWorkflowStatus.READY_FOR_TRANSLATION:
        raise OperationsError(
            status_code=400,
            code="project_not_ready_for_translation",
            message="Project must be in ready_for_translation to enqueue.",
        )

    if prep.status != PreprocessingJobStatus.COMPLETED:
        raise OperationsError(
            status_code=400,
            code="preprocessing_not_completed",
            message="Preprocessing must be completed before enqueue.",
        )

    created = repo.insert_translation_job(project_id)
    if created is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)

    updated = repo.update_project_workflow_status(project_id, ProjectWorkflowStatus.IN_TRANSLATION)
    if updated is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)
    return created
