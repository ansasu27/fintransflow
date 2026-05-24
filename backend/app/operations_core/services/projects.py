"""Project lifecycle: creation from orders and workflow status updates."""

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.contracts import (
    ProjectRead,
    ProjectWorkflowRead,
    ProjectWorkflowStatus,
)

# Linear workflow (single step forward + idempotent same status).
_WORKFLOW_SEQUENCE: tuple[ProjectWorkflowStatus, ...] = (
    ProjectWorkflowStatus.CREATED,
    ProjectWorkflowStatus.PREPROCESSING,
    ProjectWorkflowStatus.READY_FOR_TRANSLATION,
    ProjectWorkflowStatus.IN_TRANSLATION,
    ProjectWorkflowStatus.IN_REVIEW,
    ProjectWorkflowStatus.READY_FOR_DELIVERY,
    ProjectWorkflowStatus.DELIVERED,
    ProjectWorkflowStatus.CLOSED,
)

_INDEX: dict[ProjectWorkflowStatus, int] = {s: i for i, s in enumerate(_WORKFLOW_SEQUENCE)}


def default_project_title(order_id: str) -> str:
    return f"Project from order {order_id}"


def create_project_from_order(
    repo: MemoryOperationsRepository,
    order_id: str,
    title: str | None,
) -> ProjectRead:
    resolved = title.strip() if title and title.strip() else default_project_title(order_id)
    project = repo.insert_project_for_order(order_id, resolved)
    if project is None:
        raise OperationsError(status_code=404, code="order_not_found", message=order_id)
    return project


def get_project(repo: MemoryOperationsRepository, project_id: str) -> ProjectRead:
    project = repo.get_project(project_id)
    if project is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)
    return project


def get_project_workflow(repo: MemoryOperationsRepository, project_id: str) -> ProjectWorkflowRead:
    p = get_project(repo, project_id)
    return ProjectWorkflowRead(
        id=p.id,
        order_id=p.order_id,
        quote_id=p.quote_id,
        title=p.title,
        status=p.status,
        created_at=p.created_at,
    )


def update_project_status(
    repo: MemoryOperationsRepository,
    project_id: str,
    new_status: ProjectWorkflowStatus,
) -> ProjectRead:
    current = repo.get_project(project_id)
    if current is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)

    if new_status == current.status:
        return current

    i_cur = _INDEX[current.status]
    i_new = _INDEX[new_status]
    if i_new != i_cur + 1:
        raise OperationsError(
            status_code=400,
            code="invalid_status_transition",
            message=f"Cannot move from {current.status} to {new_status}; only the next stage is allowed.",
        )

    updated = repo.update_project_workflow_status(project_id, new_status)
    if updated is None:
        raise OperationsError(status_code=404, code="project_not_found", message=project_id)
    return updated
