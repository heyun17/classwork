from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from jinja2 import Environment, FileSystemLoader, select_autoescape
from pydantic import BaseModel, Field
from openai import OpenAIError

from finance_db import BASE, search
from ai_chat import ask

app = FastAPI()
templates = Environment(
    loader=FileSystemLoader(BASE),
    autoescape=select_autoescape(["html"])
)

# 검색과 AI 기능은 각각 다른 모듈에 위임한다.
def read_products(kind, keyword, term, sort):
    try:
        return search(kind, keyword, term, sort)
    except FileNotFoundError:
        raise HTTPException(503, "먼저 save_db.py를 실행하세요.")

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

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    kind: str = ""
    keyword: str = Field(default="", max_length=200)
    term: int = Field(default=0, ge=0)
    sort: str = "max"

@app.post("/api/chat")
def chat(body: ChatRequest):
    message = body.message.strip()
    if not message:
        raise HTTPException(400, "질문을 입력하세요.")

    try:
        # 나중에는 이 호출만 AI 서버의 HTTP 요청으로 바꾼다.
        answer = ask(message, body.kind, body.keyword,
                     body.term, body.sort)
        return {"answer": answer}
    except FileNotFoundError:
        raise HTTPException(503, "금융상품 DB를 먼저 준비하세요.")
    except (OpenAIError, RuntimeError) as exc:
        # API 키나 공급자 오류 본문을 브라우저에 공개하지 않는다.
        print("AI error:", type(exc).__name__)
        raise HTTPException(503, "AI 응답 실패: 서버 설정 및 API 상태를 확인하세요.")