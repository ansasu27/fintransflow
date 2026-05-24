"""Project file intake (metadata-only; binaries handled by future storage integration)."""

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.contracts import FileSourceType, ProjectFileCreate, ProjectFileRead


def register_project_file(
    repo: MemoryOperationsRepository,
    project_id: str,
    payload: ProjectFileCreate,
) -> ProjectFileRead:
    """Register file metadata; may auto-transition CREATED -> PREPROCESSING and ensure preprocessing job."""
    source = (
        payload.source_type.value
        if isinstance(payload.source_type, FileSourceType)
        else str(payload.source_type)
    )
    row = repo.insert_project_file(
        project_id=project_id,
        file_name=payload.file_name,
        mime_type=payload.mime_type,
        source_type=source,
        text_extractable=payload.text_extractable,
    )
    if row is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)
    return row


def list_project_files(repo: MemoryOperationsRepository, project_id: str) -> list[ProjectFileRead]:
    if repo.get_project(project_id) is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)
    return repo.list_project_files(project_id)
