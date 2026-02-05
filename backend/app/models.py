from sqlalchemy import Table, Column, Integer, String, DateTime, func, ForeignKey, Enum
from sqlalchemy.orm import relationship
from .database import Base

project_members = Table(
    "project_members",
    Base.metadata,
    Column("user_id", Integer, ForeignKey("users.id"), primary_key=True),
    Column("project_id", Integer, ForeignKey("projects.id"), primary_key=True),
)

class User(Base):
    __tablename__ = 'users'

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    projects_owned = relationship("Project", back_populates="owner")
    projects_joined = relationship("Project", secondary="project_members" , back_populates="members")

class Project(Base):
    __tablename__ = 'projects'

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), nullable=False)
    description = Column(String(255), nullable=True)
    owner_id = Column(Integer, ForeignKey('users.id'), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


    owner = relationship("User", back_populates="projects_owned")
    members = relationship("User", secondary="project_members", back_populates="projects_joined")
    tasks = relationship("Task", back_populates="project", cascade="all, delete-orphan")


class Task(Base):
    __tablename__ = 'tasks'

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(50), nullable=False)
    description = Column(String(255), nullable=True)
    status = Column(Enum("todo", "in_progress", "done", name="status_enum"), default="todo", nullable=False)
    status_changed_by = Column(Integer, ForeignKey('users.id'), nullable=False)
    priority = Column(Enum("low", "medium", "high", name="priority_enum"), default="medium", nullable=False)
    due_date = Column(DateTime(timezone=True), nullable=True)
    project_id = Column(Integer, ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    project = relationship("Project", back_populates="tasks")
    status_changed_by_user = relationship("User", foreign_keys="Task.status_changed_by")
