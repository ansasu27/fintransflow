"""Preprocessing job lifecycle (mock pipeline stages)."""

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.contracts import PreprocessingJobRead, PreprocessingJobStatus


def get_preprocessing_job(
    repo: MemoryOperationsRepository,
    project_id: str,
) -> PreprocessingJobRead:
    """Return preprocessing job state; 404 if project unknown or no job recorded yet."""
    if repo.get_project(project_id) is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)
    job = repo.peek_preprocessing_job(project_id)
    if job is None:
        raise OperationsError(
            status_code=404,
            code="preprocessing_job_not_found",
            message="No preprocessing job exists yet; register a file or start preprocessing.",
        )
    return job


def start_preprocessing(repo: MemoryOperationsRepository, project_id: str) -> PreprocessingJobRead:
    """
    Mark preprocessing as started (pending -> in_progress). Idempotent for later states.

    TODO: enqueue Celery/RQ job referencing object storage keys when files are real.
    """
    if repo.get_project(project_id) is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)

    job = repo.get_or_create_preprocessing_job(project_id)
    if job is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)

    if job.status == PreprocessingJobStatus.PENDING:
        updated = repo.update_preprocessing_job_status(project_id, PreprocessingJobStatus.IN_PROGRESS)
        return updated if updated else job
    return job
