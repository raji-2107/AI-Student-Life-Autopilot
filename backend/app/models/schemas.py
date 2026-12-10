from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field


class TaskCategory(StrEnum):
    COLLEGE = "College"
    PLACEMENT = "Placement"
    PERSONAL = "Personal"


class TaskPriority(StrEnum):
    LOW = "Low"
    NORMAL = "Normal"
    HIGH = "High"


class ManualTaskInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=4000)
    category: TaskCategory | None = None
    priority: TaskPriority = TaskPriority.NORMAL
    deadline: date | None = None


class ManualTaskPreview(BaseModel):
    status: str = "received"
    persisted: bool = False
    message: str
    task: ManualTaskInput
