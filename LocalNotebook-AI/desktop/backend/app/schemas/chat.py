
from datetime import datetime

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=5000
    )

    notebook_id: str = Field(
        default="default",
        min_length=1,
        max_length=100
    )

    conversation_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=36
    )

    k: int = Field(default=4, ge=1, le=20)

    max_context_chars: int = Field(
        default=12000,
        ge=1000,
        le=50000
    )

    temperature: float = Field(
        default=0.3,
        ge=0.0,
        le=2.0
    )

    max_tokens: int = Field(
        default=800,
        ge=1,
        le=4096
    )


class SourceResponse(BaseModel):
    source_id: int
    document_id: str | None = None
    file_name: str
    pages: list[int]
    page_reference: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceResponse]

    retrieved_count: int
    included_count: int
    context_characters: int
    truncated: bool


class ChatMessageResponse(BaseModel):
    id: str
    notebook_id: str
    conversation_id: str | None = None
    role: str
    message_type: str = "message"
    tool_name: str | None = None
    content: str
    sources_json: str | None = None
    created_at: datetime


class ConversationCreate(BaseModel):
    title: str = Field(
        default="Nouvelle conversation",
        min_length=1,
        max_length=200
    )


class ConversationUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class ConversationResponse(BaseModel):
    id: str
    notebook_id: str
    title: str
    created_at: datetime
    updated_at: datetime


class ToolRequest(BaseModel):
    conversation_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=36
    )


class ToolResponse(BaseModel):
    tool: str
    answer: str
    sources: list[SourceResponse]
