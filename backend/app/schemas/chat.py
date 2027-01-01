from pydantic import BaseModel, Field

class ChatRequest(BaseModel):
    question: str

class Citation(BaseModel):
    document_id: int
    filename: str
    chunk: int
    page: int | None
    excerpt: str


class ChatResponse(BaseModel):
    answer: str
    source: str | None = None
    citations: list[Citation] = Field(default_factory=list)
