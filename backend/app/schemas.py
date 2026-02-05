from pydantic import BaseModel, EmailStr, Field
from datetime import datetime
from typing import Optional, List
from enum import Enum


#Enums----------------------------------------
class TaskStatus(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"

class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


#Auth----------------------------------------
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


#User----------------------------------------
class UserBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=50, description="User's full name")
    email: EmailStr = Field(..., description="User's email address")

class UserCreate(UserBase):
    password: str = Field(..., min_length=6, max_length=100, description="User's password")

class UserResponse(UserBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True

class UserWithProjects(UserResponse):
    projects_owned: List['ProjectSummary'] = []
    projects_joined: List['ProjectSummary'] = []


#Project----------------------------------------
class ProjectBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=50, description="Project name")
    description: Optional[str] = Field(None, max_length=255, description="Project description")

class ProjectCreate(ProjectBase):
    pass

class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=50, description="New project name")
    description: Optional[str] = Field(None, max_length=255, description="New project description")

class ProjectSummary(ProjectBase):
    id: int
    owner_id: int
    owner: Optional[UserResponse] = None
    created_at: datetime

    class Config:
        from_attributes = True

class ProjectResponse(ProjectBase):
    id: int
    owner_id: int
    owner: Optional[UserResponse] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AddMemberByEmail(BaseModel):
    email: EmailStr

class ProjectWithMembers(ProjectResponse):
    members: List[UserResponse] = []

    class Config:
        from_attributes = True


#Task----------------------------------------
class TaskBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=50, description="Task title")
    description: Optional[str] = Field(None, max_length=255, description="Task description")
    status: TaskStatus = TaskStatus.TODO
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: Optional[datetime] = None

class TaskCreate(TaskBase):
    project_id: int

class TaskResponse(TaskBase):
    id: int
    project_id: int
    status_changed_by: int
    status_changed_by_user: Optional[UserResponse] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=50, description="New task title")
    description: Optional[str] = Field(None, max_length=255, description="New task description")
    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None
    due_date: Optional[datetime] = None

