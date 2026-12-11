
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    notebook_id: str
    file_name: str
    file_size: int
    pages_count: int
    status: str
    created_at: datetime
