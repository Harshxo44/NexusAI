from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class Message(BaseModel):
    role: Literal["system", "user", "assistant"] = "user"
    content: str = Field(min_length=1)


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1)
    provider: str | None = None
    model: str | None = None
    temperature: float = Field(default=0.2, ge=0, le=2)
    max_tokens: int | None = Field(default=None, ge=1, le=128000)
    session_id: UUID | None = None
    document_ids: list[str] = Field(default_factory=list, max_length=10)


class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class ChatResponse(BaseModel):
    content: str
    provider: str
    model: str
    usage: Usage
    latency_ms: int
    estimated_cost_usd: float
    sources: list[str] = Field(default_factory=list)


class StructuredChatRequest(ChatRequest):
    json_schema: dict = Field(min_length=1)

