"""Request/response shapes shared with the .NET API. Keep in sync with backend/Cavt.Api/Models/Dtos.cs."""
from pydantic import BaseModel, Field


class ChatTurn(BaseModel):
    role: str  # user | assistant
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[ChatTurn] = []
    username: str
    role: str


class Citation(BaseModel):
    documentId: str
    title: str
    chunkId: int | None = None
    page: int | None = None
    snippet: str | None = None
    status: str | None = None


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation] = []
    # no_evidence | conflict | low_ocr_confidence | superseded_source | uncertain_status
    flags: list[str] = []
    proposedActionIds: list[int] = []


class EmbedRequest(BaseModel):
    texts: list[str] = Field(min_length=1)


class EmbedResponse(BaseModel):
    vectors: list[list[float]]
