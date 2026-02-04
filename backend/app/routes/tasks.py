from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from ..dependencies import get_db, get_current_user
from ..models import User, Project, Task
from ..schemas import TaskCreate, TaskUpdate, TaskResponse
from ..logging_config import get_logger

logger = get_logger(__name__)

router = APIRouter(tags=["Tasks"])


@router.get("/projects/{project_id}/tasks", response_model=list[TaskResponse])
def get_project_tasks(
    project_id: int,
    skip: int = 0,
    limit: int = 100,
    task_status: Optional[str] = None,
    priority: Optional[str] = None,
    sort_by: Optional[str] = "created_at",
    order: Optional[str] = "desc",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get all tasks for a specific project with pagination, filtering, and sorting.

    The user must be either the owner or a member of the project.

    **Pagination:**
    - **skip**: Number of records to skip (default: 0)
    - **limit**: Maximum number of records to return (default: 100, max: 500)

    **Filtering:**
    - **task_status**: Filter by task status (todo, in_progress, done)
    - **priority**: Filter by task priority (low, medium, high)

    **Sorting:**
    - **sort_by**: Field to sort by (created_at, updated_at, due_date, priority, status, title) - default: created_at
    - **order**: Sort order (asc, desc) - default: desc

    Requires authentication (Bearer token in Authorization header).
    """

    if limit > 500:
        limit = 500


    project = db.query(Project).filter(Project.id == project_id).first()


    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project with id {project_id} not found"
        )

    # Check if user has access (is owner or member)
    is_owner = project.owner_id == current_user.id
    is_member = current_user in project.members

    if not (is_owner or is_member):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this project"
        )

    #Build query with filters
    query = db.query(Task).filter(Task.project_id == project_id)

    #Filter by status
    if task_status:
        if task_status not in ["todo", "in_progress", "done"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid status. Must be: todo, in_progress, or done"
            )
        query = query.filter(Task.status == task_status)

    #Priority filter
    if priority:
        if priority not in ["low", "medium", "high"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid priority. Must be: low, medium, or high"
            )
        query = query.filter(Task.priority == priority)

    #Sorting
    valid_sort_fields = ["created_at", "updated_at", "due_date", "priority", "status", "title"]
    if sort_by not in valid_sort_fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid sort_by field. Must be one of: {', '.join(valid_sort_fields)}"
        )

    if order not in ["asc", "desc"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid order. Must be: asc or desc"
        )

    #Sort column
    sort_column = getattr(Task, sort_by)
    if order == "desc":
        query = query.order_by(sort_column.desc())
    else:
        query = query.order_by(sort_column.asc())

    #Pagination
    tasks = query.offset(skip).limit(limit).all()

    return tasks


@router.get("/tasks/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get a specific task by ID.

    The user must be either the owner or a member of the task's project.

    Requires authentication (Bearer token in Authorization header).
    """
    # Get the task from database
    task = db.query(Task).filter(Task.id == task_id).first()

    # Check if task exists
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task with id {task_id} not found"
        )

    # Get the project to check access
    project = task.project

    # Check if user has access (is owner or member)
    is_owner = project.owner_id == current_user.id
    is_member = current_user in project.members

    if not (is_owner or is_member):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this task"
        )

    return task


@router.post("/projects/{project_id}/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    project_id: int,
    task_data: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new task in a project.

    The user must be either the owner or a member of the project.
    The current user will be recorded as the one who set the initial status.

    - **title**: Task title (required)
    - **description**: Task description (optional)
    - **status**: Task status (default: "todo")
    - **priority**: Task priority (default: "medium")
    - **due_date**: Task due date (optional)

    Requires authentication (Bearer token in Authorization header).
    """
    logger.info(f"Task creation requested: Project {project_id} by user {current_user.id}")

    try:
        #Verify the project_id in the URL matches the one in the request body
        if task_data.project_id != project_id:
            logger.warning(f"Task creation failed: Project ID mismatch - URL: {project_id}, Body: {task_data.project_id}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Project ID in URL must match project_id in request body"
            )

        #Get the project from database
        project = db.query(Project).filter(Project.id == project_id).first()

        #Check if project exists
        if not project:
            logger.warning(f"Task creation failed: Project {project_id} not found")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with id {project_id} not found"
            )

        #Check if user has access (is owner or member)
        is_owner = project.owner_id == current_user.id
        is_member = current_user in project.members

        if not (is_owner or is_member):
            logger.warning(f"Task creation forbidden: User {current_user.id} has no access to project {project_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have access to this project"
            )

        #Create new task with current user as status_changed_by
        new_task = Task(
            title=task_data.title,
            description=task_data.description,
            status=task_data.status,
            priority=task_data.priority,
            due_date=task_data.due_date,
            project_id=project_id,
            #Track who set the initial status
            status_changed_by=current_user.id
        )

        db.add(new_task)
        db.commit()
        db.refresh(new_task)

        logger.info(f"Task created successfully: {new_task.id} in project {project_id} by user {current_user.id}")
        return new_task

    except HTTPException:
        raise
    except IntegrityError as e:
        db.rollback()
        logger.error(f"Database integrity error during task creation: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Database constraint violated. Please check your input."
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Error creating task in project {project_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while creating the task"
        )


@router.put("/tasks/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    task_data: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update a task's fields.

    The user must be either the owner or a member of the task's project.
    If the status is changed, the current user will be recorded as status_changed_by.

    - **title**: New task title (optional)
    - **description**: New task description (optional)
    - **status**: New task status (optional) - will update status_changed_by if changed
    - **priority**: New task priority (optional)
    - **due_date**: New task due date (optional)

    Requires authentication (Bearer token in Authorization header).
    """
    logger.info(f"Task update requested: Task {task_id} by user {current_user.id}")

    try:
        task = db.query(Task).filter(Task.id == task_id).first()

        if not task:
            logger.warning(f"Task update failed: Task {task_id} not found")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task with id {task_id} not found"
            )

        #Get the project to check access
        project = task.project

        #Check if user has access (is owner or member)
        is_owner = project.owner_id == current_user.id
        is_member = current_user in project.members

        if not (is_owner or is_member):
            logger.warning(f"Task update forbidden: User {current_user.id} has no access to task {task_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have access to this task"
            )

        #Track if status is being changed
        status_changed = False

        #Update fields if provided
        if task_data.title is not None:
            task.title = task_data.title
        if task_data.description is not None:
            task.description = task_data.description
        if task_data.status is not None and task_data.status != task.status:
            task.status = task_data.status
            status_changed = True
        if task_data.priority is not None:
            task.priority = task_data.priority
        if task_data.due_date is not None:
            task.due_date = task_data.due_date

        #Update status_changed_by if status was changed
        if status_changed:
            task.status_changed_by = current_user.id
            logger.info(f"Task {task_id} status changed to {task_data.status} by user {current_user.id}")

        db.commit()
        db.refresh(task)

        logger.info(f"Task updated successfully: {task_id} by user {current_user.id}")
        return task

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Error updating task {task_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while updating the task"
        )


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete a task.

    The user must be either the owner or a member of the task's project.

    Requires authentication (Bearer token in Authorization header).
    """
    logger.info(f"Task deletion requested: Task {task_id} by user {current_user.id}")

    try:
        task = db.query(Task).filter(Task.id == task_id).first()

        if not task:
            logger.warning(f"Task deletion failed: Task {task_id} not found")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task with id {task_id} not found"
            )

        #Get the project to check access
        project = task.project

        #Check if user has access (is owner or member)
        is_owner = project.owner_id == current_user.id
        is_member = current_user in project.members

        if not (is_owner or is_member):
            logger.warning(f"Task deletion forbidden: User {current_user.id} has no access to task {task_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have access to this task"
            )

        db.delete(task)
        db.commit()

        logger.info(f"Task deleted successfully: {task_id} by user {current_user.id}")
        return None

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Error deleting task {task_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while deleting the task"
        )
