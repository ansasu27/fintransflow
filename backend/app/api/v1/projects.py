"""Project HTTP routes (Operations Core)."""

from fastapi import APIRouter, Body

from app.api.deps import OperationsRepositoryDep
from app.api.v1.http_utils import run_operation
from app.operations_core.services import file_classification as classification_service
from app.operations_core.services import operations_summary as operations_summary_service
from app.operations_core.services import preprocessing_ops as preprocessing_service
from app.operations_core.services import project_files as project_files_service
from app.operations_core.services import projects as projects_service
from app.operations_core.services import review_resolution as review_resolution_service
from app.operations_core.services import translation_jobs as translation_jobs_service
from app.shared.contracts import (
    ClassifyFilesResponse,
    OperationsSummaryResponse,
    PreprocessingJobResponse,
    ProjectCreateFromOrder,
    ProjectFileCreate,
    ProjectFileResponse,
    ProjectFilesListResponse,
    ProjectResponse,
    ProjectStatusUpdate,
    ProjectDeliveryStatusResponse,
    ProjectWorkflowResponse,
    ResolveReviewBlockResponse,
    TranslationJobResponse,
)
from app.translation_intel_core.services import delivery as delivery_service

router = APIRouter()


@router.post("/from-order/{order_id}", response_model=ProjectResponse)
def create_project_from_order(
    order_id: str,
    repo: OperationsRepositoryDep,
    body: ProjectCreateFromOrder | None = Body(default=None),
) -> ProjectResponse:
    title = body.title if body is not None else None
    data = run_operation(lambda: projects_service.create_project_from_order(repo, order_id, title))
    return ProjectResponse(data=data)


@router.post("/{project_id}/files", response_model=ProjectFileResponse, status_code=201)
def register_project_file(
    project_id: str,
    payload: ProjectFileCreate,
    repo: OperationsRepositoryDep,
) -> ProjectFileResponse:
    data = run_operation(lambda: project_files_service.register_project_file(repo, project_id, payload))
    return ProjectFileResponse(data=data)


@router.get("/{project_id}/files", response_model=ProjectFilesListResponse)
def list_project_files(project_id: str, repo: OperationsRepositoryDep) -> ProjectFilesListResponse:
    data = run_operation(lambda: project_files_service.list_project_files(repo, project_id))
    return ProjectFilesListResponse(data=data)


@router.post("/{project_id}/classify-files", response_model=ClassifyFilesResponse)
def classify_project_files(project_id: str, repo: OperationsRepositoryDep) -> ClassifyFilesResponse:
    data = run_operation(lambda: classification_service.classify_all_project_files(repo, project_id))
    return ClassifyFilesResponse(data=data)


@router.get("/{project_id}/preprocessing", response_model=PreprocessingJobResponse)
def get_preprocessing_job(project_id: str, repo: OperationsRepositoryDep) -> PreprocessingJobResponse:
    data = run_operation(lambda: preprocessing_service.get_preprocessing_job(repo, project_id))
    return PreprocessingJobResponse(data=data)


@router.post("/{project_id}/start-preprocessing", response_model=PreprocessingJobResponse)
def start_preprocessing(project_id: str, repo: OperationsRepositoryDep) -> PreprocessingJobResponse:
    data = run_operation(lambda: preprocessing_service.start_preprocessing(repo, project_id))
    return PreprocessingJobResponse(data=data)


@router.post("/{project_id}/enqueue-translation", response_model=TranslationJobResponse)
def enqueue_translation(project_id: str, repo: OperationsRepositoryDep) -> TranslationJobResponse:
    data = run_operation(lambda: translation_jobs_service.enqueue_translation(repo, project_id))
    return TranslationJobResponse(data=data)


@router.get("/{project_id}/translation-job", response_model=TranslationJobResponse)
def get_translation_job(project_id: str, repo: OperationsRepositoryDep) -> TranslationJobResponse:
    data = run_operation(lambda: translation_jobs_service.get_translation_job(repo, project_id))
    return TranslationJobResponse(data=data)


@router.post("/{project_id}/resolve-review-block", response_model=ResolveReviewBlockResponse)
def resolve_review_block(project_id: str, repo: OperationsRepositoryDep) -> ResolveReviewBlockResponse:
    data = run_operation(lambda: review_resolution_service.resolve_review_block(repo, project_id))
    return ResolveReviewBlockResponse(data=data)


@router.get("/{project_id}/operations-summary", response_model=OperationsSummaryResponse)
def get_operations_summary(project_id: str, repo: OperationsRepositoryDep) -> OperationsSummaryResponse:
    data = run_operation(lambda: operations_summary_service.get_operations_summary(repo, project_id))
    return OperationsSummaryResponse(data=data)


@router.get("/{project_id}/workflow", response_model=ProjectWorkflowResponse)
def get_project_workflow(project_id: str, repo: OperationsRepositoryDep) -> ProjectWorkflowResponse:
    data = run_operation(lambda: projects_service.get_project_workflow(repo, project_id))
    return ProjectWorkflowResponse(data=data)


@router.get("/{project_id}/delivery-status", response_model=ProjectDeliveryStatusResponse)
def get_project_delivery_status(project_id: str, repo: OperationsRepositoryDep) -> ProjectDeliveryStatusResponse:
    data = run_operation(lambda: delivery_service.get_project_delivery_status(repo, project_id))
    return ProjectDeliveryStatusResponse(data=data)


@router.patch("/{project_id}/status", response_model=ProjectResponse)
def patch_project_status(
    project_id: str,
    payload: ProjectStatusUpdate,
    repo: OperationsRepositoryDep,
) -> ProjectResponse:
    data = run_operation(
        lambda: projects_service.update_project_status(repo, project_id, payload.status)
    )
    return ProjectResponse(data=data)


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(project_id: str, repo: OperationsRepositoryDep) -> ProjectResponse:
    data = run_operation(lambda: projects_service.get_project(repo, project_id))
    return ProjectResponse(data=data)
