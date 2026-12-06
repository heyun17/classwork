from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from jinja2 import Environment, FileSystemLoader, select_autoescape
import os
import sqlite3
from pathlib import Path
import httpx
from pydantic import ValidationError

from shared.finance_db import search
from shared.contracts import ChatRequest, ChatResponse

app = FastAPI()
templates = Environment(
    loader=FileSystemLoader(Path(__file__).resolve().parent),
    autoescape=select_autoescape(["html"])
)

# 검색과 AI 기능은 각각 다른 모듈에 위임한다.
def read_products(kind, keyword, term, sort):
    try:
        return search(kind, keyword, term, sort)
    except (FileNotFoundError, sqlite3.Error):
        raise HTTPException(503, "먼저 python -m ai.save_db를 실행하거나 DB를 준비하세요.") from None

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/api/products")
def api_products(kind: str = "", keyword: str = "",
                 term: int = 0, sort: str = "max"):
    return read_products(kind, keyword, term, sort)

@app.get("/", response_class=HTMLResponse)
def home(kind: str = "", keyword: str = "",
         term: int = 0, sort: str = "max"):
    data = read_products(kind, keyword, term, sort)
    return templates.get_template("index.html").render(
        **data, kind=kind, keyword=keyword, term=term, sort=sort
    )

@app.post("/api/chat", response_model=ChatResponse)
def chat(body: ChatRequest):
    message = body.message.strip()
    if not message:
        raise HTTPException(400, "질문을 입력하세요.")

    url = os.getenv("AI_SERVER_URL", "http://127.0.0.1:8001").rstrip("/")
    payload = body.model_dump()
    payload["message"] = message
    try:
        # 내부 서비스 요청. 자동 재시도하지 않으며 시스템 프록시를 경유하지 않는다.
        response = httpx.post(url + "/api/chat", json=payload,
                              timeout=60, trust_env=False)
    except httpx.TimeoutException:
        raise HTTPException(504, "AI 서버 응답 시간이 초과되었습니다.") from None
    except (httpx.RequestError, httpx.InvalidURL):
        raise HTTPException(502, "AI 서버에 연결할 수 없습니다.") from None

    if response.status_code != 200:
        messages = {
            400: "AI 질문을 확인하세요.",
            422: "AI 요청 형식이 올바르지 않습니다.",
            503: "AI 서비스를 사용할 수 없습니다.",
            504: "AI 서버 응답 시간이 초과되었습니다."
        }
        status = response.status_code if response.status_code in messages else 502
        raise HTTPException(status, messages.get(status, "AI 서버 응답 오류"))
    try:
        result = ChatResponse.model_validate(response.json())
        if not result.answer.strip():
            raise ValueError("empty answer")
    except (ValueError, ValidationError):
        raise HTTPException(502, "AI 서버 응답 형식 오류") from None
    return result
