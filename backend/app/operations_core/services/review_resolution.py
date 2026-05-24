"""Manual resolution of OCR / preprocessing review blocks (simulated operator action).

TODO: Wire to real OCR vendor webhooks or human review queue completion from Translation Intel.
"""

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.contracts import (
    PreprocessingJobStatus,
    ProjectWorkflowStatus,
    ResolveReviewBlockResult,
)


def resolve_review_block(repo: MemoryOperationsRepository, project_id: str) -> ResolveReviewBlockResult:
    """
    Clear a `review_required` preprocessing state and unblock the project toward translation.

    Sets preprocessing job to `completed` and, when the project is still in `preprocessing`,
    advances it to `ready_for_translation`.
    """
    project = repo.get_project(project_id)
    if project is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)

    prep = repo.peek_preprocessing_job(project_id)
    if prep is None:
        raise OperationsError(
            status_code=400,
            code="preprocessing_job_missing",
            message="No preprocessing job exists for this project.",
        )

    if prep.status != PreprocessingJobStatus.REVIEW_REQUIRED:
        raise OperationsError(
            status_code=400,
            code="no_review_block_to_resolve",
            message="Preprocessing is not blocked on review.",
        )

    updated_prep = repo.update_preprocessing_job_status(project_id, PreprocessingJobStatus.COMPLETED)
    if updated_prep is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)

    proj_read = project
    if project.status == ProjectWorkflowStatus.PREPROCESSING:
        advanced = repo.update_project_workflow_status(project_id, ProjectWorkflowStatus.READY_FOR_TRANSLATION)
        if advanced:
            proj_read = advanced

    return ResolveReviewBlockResult(project=proj_read, preprocessing_job=updated_prep)
