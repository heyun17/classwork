"""브라우저/Web/AI 간 기존 JSON 계약."""
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    kind: str = ""
    keyword: str = Field(default="", max_length=200)
    term: int = Field(default=0, ge=0)
    sort: str = "max"


class ChatResponse(BaseModel):
    answer: str = Field(min_length=1)
