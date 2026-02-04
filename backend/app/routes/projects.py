from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from ..dependencies import get_db, get_current_user
from ..models import User, Project
from ..schemas import ProjectResponse, ProjectCreate, ProjectUpdate, AddMember, ProjectWithMembers
from ..logging_config import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get a specific project by ID.

    The user must be either:
    - The project owner, OR
    - A member of the project

    Requires authentication (Bearer token in Authorization header).
    """
    project = db.query(Project).filter(Project.id == project_id).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project with id {project_id} not found"
        )

    #Check if user has access (is owner or member)
    is_owner = project.owner_id == current_user.id
    is_member = current_user in project.members

    if not (is_owner or is_member):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this project"
        )

    return project


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    project_data: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new project.

    The authenticated user will automatically be set as the project owner.

    - **name**: Project name (required)
    - **description**: Project description (optional)

    Requires authentication (Bearer token in Authorization header).
    """
    logger.info(f"Project creation requested by user {current_user.id}: {project_data.name}")

    try:
        #Create new project with current user as owner
        new_project = Project(
            name=project_data.name,
            description=project_data.description,
            owner_id=current_user.id
        )

        db.add(new_project)
        db.commit()
        db.refresh(new_project)

        logger.info(f"Project created successfully: {new_project.id} - {new_project.name} by user {current_user.id}")
        return new_project

    except IntegrityError as e:
        db.rollback()
        logger.error(f"Database integrity error during project creation: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Database constraint violated. Please check your input."
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Error creating project for user {current_user.id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while creating the project"
        )


@router.put("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    project_data: ProjectUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update a project's name and/or description.

    Only the project owner can update the project.

    - **name**: New project name (optional)
    - **description**: New project description (optional)

    Requires authentication (Bearer token in Authorization header).
    """
    logger.info(f"Project update requested: Project {project_id} by user {current_user.id}")

    try:
        project = db.query(Project).filter(Project.id == project_id).first()

        if not project:
            logger.warning(f"Project update failed: Project {project_id} not found")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with id {project_id} not found"
            )

        #Only owner can update the project
        if project.owner_id != current_user.id:
            logger.warning(f"Project update forbidden: User {current_user.id} is not owner of project {project_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the project owner can update the project"
            )

        #Update fields if provided
        if project_data.name is not None:
            project.name = project_data.name
        if project_data.description is not None:
            project.description = project_data.description

        db.commit()
        db.refresh(project)

        logger.info(f"Project updated successfully: {project_id} by user {current_user.id}")
        return project

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Error updating project {project_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while updating the project"
        )


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete a project.

    Only the project owner can delete the project.
    This will also delete all tasks associated with the project (cascade delete).

    Requires authentication (Bearer token in Authorization header).
    """
    logger.info(f"Project deletion requested: Project {project_id} by user {current_user.id}")

    try:
        #Get the project from database
        project = db.query(Project).filter(Project.id == project_id).first()

        #Check if project exists
        if not project:
            logger.warning(f"Project deletion failed: Project {project_id} not found")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with id {project_id} not found"
            )

        #Only owner can delete the project
        if project.owner_id != current_user.id:
            logger.warning(f"Project deletion forbidden: User {current_user.id} is not owner of project {project_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the project owner can delete the project"
            )

        db.delete(project)
        db.commit()

        logger.info(f"Project deleted successfully: {project_id} by user {current_user.id}")
        return None

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Error deleting project {project_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while deleting the project"
        )


@router.get("/{project_id}/members", response_model=ProjectWithMembers)
def get_project_members(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get all members of a project.

    The user must be either the owner or a member of the project to view members.

    Requires authentication (Bearer token in Authorization header).
    """
    project = db.query(Project).filter(Project.id == project_id).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project with id {project_id} not found"
        )

    #Check if user has access (is owner or member)
    is_owner = project.owner_id == current_user.id
    is_member = current_user in project.members

    if not (is_owner or is_member):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this project"
        )

    return project


@router.post("/{project_id}/members", response_model=ProjectWithMembers, status_code=status.HTTP_201_CREATED)
def add_project_member(
    project_id: int,
    member_data: AddMember,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Add a member to a project.

    Only the project owner can add members.

    - **user_id**: ID of the user to add as a member

    Requires authentication (Bearer token in Authorization header).
    """
    project = db.query(Project).filter(Project.id == project_id).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project with id {project_id} not found"
        )

    #Only owner can add members
    if project.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the project owner can add members"
        )

    #Get the user to add
    user_to_add = db.query(User).filter(User.id == member_data.user_id).first()
    if not user_to_add:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with id {member_data.user_id} not found"
        )

    #Check if user is already a member
    if user_to_add in project.members:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User is already a member of this project"
        )

    #Check if user is the owner (owner doesn't need to be a member)
    if user_to_add.id == project.owner_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Project owner doesn't need to be added as a member"
        )

    #Add user to project members
    project.members.append(user_to_add)
    db.commit()
    db.refresh(project)

    return project


@router.delete("/{project_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_project_member(
    project_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Remove a member from a project.

    Only the project owner can remove members.

    Requires authentication (Bearer token in Authorization header).
    """
    project = db.query(Project).filter(Project.id == project_id).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project with id {project_id} not found"
        )

    #Only owner can remove members
    if project.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the project owner can remove members"
        )

    #Get the user to remove
    user_to_remove = db.query(User).filter(User.id == user_id).first()
    if not user_to_remove:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with id {user_id} not found"
        )

    #Check if user is a member
    if user_to_remove not in project.members:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User is not a member of this project"
        )

    #Remove user from project members
    project.members.remove(user_to_remove)
    db.commit()

    return None
