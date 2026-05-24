"""Heuristic file classification and post-classification workflow routing."""

from __future__ import annotations

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.contracts import (
    ClassifiedFileRead,
    ClassifyFilesResult,
    FileClassificationKind,
    PreprocessingJobStatus,
    ProjectRead,
    ProjectWorkflowStatus,
)


DOCX_MIMES = frozenset(
    {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/msword",
    }
)
PDF_MIME = "application/pdf"


def infer_classification(
    *,
    mime_type: str,
    text_extractable: bool | None,
) -> tuple[FileClassificationKind, bool, bool]:
    """
    Return (kind, ocr_required, extractable_text).

    TODO: Replace heuristics with libmagic / document sniffing and translation-intel parsers.
    """
    m = mime_type.lower().strip()
    if m in DOCX_MIMES:
        return FileClassificationKind.DOCX, False, True
    if m == PDF_MIME:
        if text_extractable is True:
            return FileClassificationKind.PDF_TEXT, False, True
        return FileClassificationKind.PDF_SCANNED, True, False
    if m.startswith("image/"):
        return FileClassificationKind.IMAGE, True, False
    return FileClassificationKind.UNKNOWN, True, False


def classify_all_project_files(
    repo: MemoryOperationsRepository,
    project_id: str,
) -> ClassifyFilesResult:
    """
    Classify every file on the project, update preprocessing job, and apply workflow automation:

    - Any OCR path -> job `review_required`, project stays in `preprocessing` when applicable.
    - No OCR -> job `completed`, project may advance `preprocessing` -> `ready_for_translation`.
    """
    project = repo.get_project(project_id)
    if project is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)

    file_ids = repo.get_project_file_ids(project_id)
    if not file_ids:
        raise OperationsError(
            status_code=400,
            code="no_files_to_classify",
            message="Register at least one file before classification.",
        )

    # Move job into an active processing state when still pending.
    job = repo.get_or_create_preprocessing_job(project_id)
    if job is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)
    if job.status == PreprocessingJobStatus.PENDING:
        repo.update_preprocessing_job_status(project_id, PreprocessingJobStatus.IN_PROGRESS)

    classified: list[ClassifiedFileRead] = []
    any_ocr = False
    files = repo.list_project_files(project_id)
    by_id = {f.id: f for f in files}

    for fid in file_ids:
        meta = by_id.get(fid)
        if meta is None:
            continue
        kind, ocr_required, extractable_text = infer_classification(
            mime_type=meta.mime_type,
            text_extractable=meta.text_extractable,
        )
        read = repo.upsert_file_classification(
            fid,
            kind=kind,
            ocr_required=ocr_required,
            extractable_text=extractable_text,
        )
        if read:
            classified.append(read)
        if ocr_required:
            any_ocr = True

    if any_ocr:
        repo.update_preprocessing_job_status(project_id, PreprocessingJobStatus.REVIEW_REQUIRED)
        # Keep project in preprocessing for operator / OCR pipeline follow-up.
        updated_project = repo.get_project(project_id)
    else:
        repo.update_preprocessing_job_status(project_id, PreprocessingJobStatus.COMPLETED)
        updated_project = _maybe_advance_after_clean_classification(repo, project_id)

    job_after = repo.get_or_create_preprocessing_job(project_id)
    assert job_after is not None
    final_project = updated_project if updated_project is not None else repo.get_project(project_id)
    assert final_project is not None

    return ClassifyFilesResult(
        classified=classified,
        preprocessing_job=job_after,
        project=final_project,
    )


def _maybe_advance_after_clean_classification(
    repo: MemoryOperationsRepository,
    project_id: str,
) -> ProjectRead | None:
    """If project is still in preprocessing and no OCR is required, advance one workflow step."""
    current = repo.get_project(project_id)
    if current is None:
        return None
    if current.status != ProjectWorkflowStatus.PREPROCESSING:
        return current
    return repo.update_project_workflow_status(project_id, ProjectWorkflowStatus.READY_FOR_TRANSLATION)
