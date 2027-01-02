from pydantic import BaseModel, Field

class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=8000)
    conversation_id: str | None = Field(default=None, min_length=1, max_length=64)

class Citation(BaseModel):
    document_id: int
    filename: str
    chunk: int
    page: int | None
    excerpt: str


class ChatResponse(BaseModel):
    conversation_id: str
    answer: str
    source: str | None = None
    citations: list[Citation] = Field(default_factory=list)
