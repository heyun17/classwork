"""AI 전용 FastAPI 서버. Web 서버의 HTTP 요청을 처리한다."""
import sqlite3
from fastapi import FastAPI, HTTPException
from openai import OpenAIError
from ai.ai_chat import ask
from shared.contracts import ChatRequest, ChatResponse

app = FastAPI()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/chat", response_model=ChatResponse)
def chat(body: ChatRequest):
    message = body.message.strip()
    if not message:
        raise HTTPException(400, "질문을 입력하세요.")
    try:
        answer = ask(message, body.kind, body.keyword, body.term, body.sort)
        if not isinstance(answer, str) or not answer.strip():
            raise RuntimeError("AI 응답 없음")
        return {"answer": answer}
    except (FileNotFoundError, sqlite3.Error):
        raise HTTPException(503, "금융상품 DB를 먼저 준비하세요.") from None
    except (OpenAIError, RuntimeError) as exc:
        print("AI error:", type(exc).__name__)
        raise HTTPException(503, "AI 응답 실패: 서버 설정 및 API 상태를 확인하세요.") from None
