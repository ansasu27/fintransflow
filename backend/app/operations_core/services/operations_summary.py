"""Aggregated Operations Core snapshot for a project."""

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.contracts import OperationsSummaryRead


def get_operations_summary(
    repo: MemoryOperationsRepository,
    project_id: str,
) -> OperationsSummaryRead:
    project = repo.get_project(project_id)
    if project is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)

    files = repo.list_project_files(project_id)
    classifications = repo.list_classifications_for_project(project_id)
    preprocessing_job = repo.peek_preprocessing_job(project_id)
    translation_job = repo.peek_translation_job(project_id)

    return OperationsSummaryRead(
        project=project,
        files=files,
        classifications=classifications,
        preprocessing_job=preprocessing_job,
        translation_job=translation_job,
    )
