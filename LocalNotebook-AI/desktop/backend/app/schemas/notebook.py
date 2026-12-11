
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class NotebookCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None


class NotebookUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = None


class NotebookResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime
    documents_count: int = 0
