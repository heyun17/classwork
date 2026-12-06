# notion-rest-lab 파이썬 파일 기능명세서

- 대상 프로젝트: `D:\OneDrive\#classes\December\1204\classwork\notion-rest-lab`
- 작성 기준일: 2026-12-04
- 문서 성격: 소스코드에 구현된 현재 기능(As-Is) 명세
- 대상 파일: `ai_chat.py`, `app.py`, `finance_db.py`, `fss_api.py`, `notion_lab.py`, `recommend.py`, `save_db.py`

## 1. 시스템 개요

이 프로젝트는 금융감독원 금융상품 API에서 예금·적금 상품을 수집하고, SQLite에 저장한 뒤, FastAPI 웹 화면과 OpenAI 기반 챗봇으로 검색·설명하는 교육용 애플리케이션이다. 별도 흐름으로 Notion 회원 데이터베이스를 조회하고, 회원 조건에 맞는 금융상품 추천 결과를 GPT로 생성하여 Notion 페이지와 회원 레코드에 저장한다.

```text
FSS API
  └─ fss_api.py ──> fss_sample.json / fss_deposit.json
                         └─ save_db.py ──> finance.db
                                             ├─ finance_db.py ──> app.py ──> index.html
                                             └─ recommend.py ──> OpenAI ──> Notion

Notion 회원 DB ──> notion_lab.py ──> recommend.py
```

### 1.1 주요 사용자 흐름

1. `.env`에 FSS 인증키를 설정하고 `fss_api.py`로 예금·적금 원천 JSON을 생성한다.
2. `save_db.py`로 두 JSON을 검증·적재하여 `finance.db`를 새 스냅샷으로 만든다.
3. `uvicorn app:app --reload`로 웹 서버를 실행한다.
4. 사용자는 유형, 은행명·상품명, 가입 기간, 금리 정렬 기준으로 상품을 조회한다.
5. 현재 검색 조건과 결과 일부를 포함하여 `/api/chat`으로 질문하면 AI 설명을 받는다.
6. Notion 회원 정보를 준비한 뒤 `recommend.py`를 실행하면 회원별 추천 상세 페이지와 링크가 생성된다.

## 2. 공통 설정 및 데이터 규칙

### 2.1 환경변수

| 변수 | 사용 파일 | 용도 | 필수 여부 |
|---|---|---|---|
| `FSS_API_KEY` | `fss_api.py` | 금융감독원 API 인증키 | FSS 수집 시 필수 |
| `OPENAI_API_KEY` | `ai_chat.py`, `recommend.py` | OpenAI API 인증 | AI 기능 사용 시 필수 |
| `OPENAI_MODEL` | `ai_chat.py`, `recommend.py` | 사용할 OpenAI 모델명 | 선택, 기본값 `gpt-4o-mini` |
| `NOTION_TOKEN` | `notion_lab.py` | Notion Integration Bearer 토큰 | Notion 기능 사용 시 필수 |
| `NOTION_MEMBER_DB_ID` | `notion_lab.py` | 회원 Database ID | Notion 기능 사용 시 필수 |
| `NOTION_PAGE_ID` | `notion_lab.py` | 연결 확인 대상 보고서 페이지 ID | `check` 명령 시 필수 |

`notion_lab.py`는 모듈 import 시점에 `NOTION_TOKEN`을 읽으므로, Notion 토큰이 없으면 해당 모듈을 import하는 흐름도 시작되지 않는다.

### 2.2 SQLite 데이터 모델

#### `products`

상품의 기본 정보 1건을 저장한다.

| 컬럼 | 의미 |
|---|---|
| `product_type` | `예금` 또는 `적금` |
| `fin_co_no` | 금융회사 번호 |
| `fin_prdt_cd` | 금융상품 코드 |
| `kor_co_nm` | 금융회사명 |
| `fin_prdt_nm` | 상품명 |
| `join_member` | 가입 대상 |
| `spcl_cnd` | 우대 조건 |

기본키는 `(product_type, fin_co_no, fin_prdt_cd)`이다.

#### `product_options`

상품별 가입 기간·금리 옵션을 저장한다. 기본키는 `(product_type, fin_co_no, fin_prdt_cd, save_trm, intr_rate_type, rsrv_type)`이다. `products`와 동일 상품 식별자로 외래키 관계를 가진다.

## 3. 파일별 기능명세

## 3.1 `fss_api.py` — 금융감독원 상품 API 수집

### 목적

금융감독원 금융상품 비교공시 API의 예금 또는 적금 상품을 1페이지 조회하고, 직접 실행 시 응답을 로컬 JSON 파일로 저장한다.

### 외부 연동

- 기본 URL: `https://finlife.fss.or.kr/finlifeapi`
- 예금 endpoint: `/depositProductsSearch.json`
- 적금 endpoint: `/savingProductsSearch.json`
- 요청 방식: HTTP GET
- 요청 파라미터: `auth`, `topFinGrpNo=020000`, `pageNo`
- HTTP timeout: 30초

### 함수 명세: `fetch_page(product_type, page=1)`

| 항목 | 명세 |
|---|---|
| 입력 | `product_type`: `예금` 또는 `적금`; `page`: 조회 페이지 번호(기본 1) |
| 처리 | 상품 유형에 맞는 URL을 선택하고 FSS API를 호출한다. HTTP 상태 코드와 API 내부 `err_cd`를 모두 검증한다. |
| 반환 | FSS 응답의 `result` 객체(dict) |
| 성공 조건 | HTTP 상태 코드가 200이고 `result.err_cd == "000"` |
| 오류 | 잘못된 상품 유형은 `ValueError`; 인증키 누락은 `RuntimeError`; 네트워크·JSON 구조·HTTP 오류는 `RuntimeError` |
| 보안 | 인증키가 포함된 요청 URL을 출력하지 않는다. |

### 직접 실행 기능

`python fss_api.py` 실행 시:

1. 콘솔에서 `예금` 또는 `적금`을 입력한다.
2. 선택 유형의 1페이지를 조회한다.
3. 응답을 화면에 JSON으로 출력한다.
4. `적금`은 `fss_sample.json`, `예금`은 `fss_deposit.json`에 UTF-8로 저장한다.

### 제약사항

- 직접 실행은 항상 첫 페이지만 조회한다.
- `page` 값의 양수 여부를 별도로 검증하지 않는다.
- 원천 JSON 저장 경로는 현재 작업 디렉터리 기준 상대경로이다.

## 3.2 `save_db.py` — 원천 JSON 검증 및 SQLite 적재

### 목적

FSS API 응답 JSON 두 개를 읽어 상품 기본 정보와 금리 옵션을 SQLite `finance.db`에 저장한다. 실행할 때마다 기존 스냅샷을 삭제하고 새 데이터로 교체한다.

### 함수 명세

#### `load_json()`

| 항목 | 명세 |
|---|---|
| 입력 | `fss_sample.json`, `fss_deposit.json` |
| 처리 | 각 파일을 UTF-8 JSON으로 읽고 `err_cd == "000"`, `baseList`·`optionList` 비어 있지 않음을 확인한다. |
| 반환 | `{ "적금": <JSON>, "예금": <JSON> }` |
| 오류 | 파일 없음·JSON 파싱 실패는 원래 예외로 전달; API 오류 또는 데이터 없음은 `RuntimeError` |

#### `create_tables(conn)`

`products`와 `product_options` 테이블을 `CREATE TABLE IF NOT EXISTS`로 생성한다. 상품과 옵션 간 외래키 구조를 정의하지만, 외래키 활성화는 호출자인 `main()`에서 수행한다.

#### `save(conn, sources)`

1. `product_options`를 먼저 삭제한다.
2. `products`를 삭제한다.
3. `baseList`를 `products`에 일괄 삽입한다.
4. `optionList`를 `product_options`에 일괄 삽입한다.
5. `save_trm`은 정수로 변환하고, 비어 있는 `rsrv_type`은 빈 문자열로 저장한다.

반환값은 없으며, DB 변경은 전달받은 연결의 트랜잭션에 속한다.

### 직접 실행 기능: `main()`

`python save_db.py` 실행 시 두 JSON을 검증하고 SQLite 연결을 생성한다. 외래키를 활성화한 트랜잭션 안에서 테이블 생성과 데이터 교체를 수행한다. 저장 실패 시 트랜잭션 롤백으로 기존 데이터 보존을 시도한다. 완료 후 테이블별 상품 유형 건수를 출력한다.

### 제약사항

- 새 데이터 적재는 증분 저장이 아니라 전체 스냅샷 교체 방식이다.
- JSON 내 상품과 옵션의 키 누락, 중복 기본키 등은 별도 메시지로 변환하지 않는다.
- 두 원천 파일이 모두 있어야 실행할 수 있다.

## 3.3 `finance_db.py` — 금융상품 검색 서비스

### 목적

SQLite의 금융상품 기본 정보와 금리 옵션을 조인하여 웹 화면과 AI 챗봇이 사용할 검색 결과를 제공한다.

### 상수

- `BASE`: 현재 파이썬 파일이 있는 프로젝트 디렉터리
- `DB`: `BASE / "finance.db"`

### 함수 명세: `search(kind="", keyword="", term=0, sort="max")`

| 항목 | 명세 |
|---|---|
| `kind` | `예금` 또는 `적금`일 때만 상품 유형 필터 적용; 그 외 값은 전체 유형으로 처리 |
| `keyword` | 금융회사명 또는 상품명에 대한 부분 일치 검색 |
| `term` | 0이면 전체 기간; 양수이면 `save_trm`과 정확히 일치 |
| `sort` | `base`이면 기본금리 `intr_rate`, 그 외에는 최고 우대금리 `intr_rate2` 기준 |
| 반환 | `deposit`, `saving`, `rows`를 포함하는 dict |
| 결과 행 | 상품 유형, 금융회사명, 상품명, 기간, 기본금리, 최고 우대금리 |
| 최대 건수 | 금리 옵션 기준 최대 100건 |
| 오류 | `finance.db`가 없으면 `FileNotFoundError` |

정렬 시 금리 NULL을 뒤로 보내고 내림차순으로 정렬한다. `deposit`·`saving` 카운트는 `products` 상품 수이며 `rows`는 옵션 수이므로 서로 다른 수치일 수 있다.

## 3.4 `ai_chat.py` — 검색 결과 기반 금융상품 AI 설명

### 목적

사용자의 자연어 질문과 현재 검색 조건에 해당하는 금융상품 DB 결과를 OpenAI Responses API에 전달하여 한국어 설명을 생성한다.

### 함수 명세: `ask(message, kind="", keyword="", term=0, sort="max")`

1. `OPENAI_API_KEY` 존재 여부를 확인한다.
2. `finance_db.search()`로 현재 검색 조건을 재조회한다.
3. 검색 옵션 중 앞에서부터 최대 30건을 AI 컨텍스트로 제한한다.
4. 상품 수, 검색 조건, 제공 옵션 수, 상품 행을 JSON으로 직렬화한다.
5. OpenAI Responses API를 호출한다.

| 항목 | 명세 |
|---|---|
| 입력 | 질문 문자열 및 상품 검색 조건 |
| 모델 | `OPENAI_MODEL`, 없으면 `gpt-4o-mini` |
| timeout/retry | timeout 30초, 재시도 0회 |
| 출력 제한 | `max_output_tokens=700` |
| 반환 | 완료된 응답의 `output_text` 문자열 |
| 오류 | API 키 누락 또는 미완료·빈 응답은 `RuntimeError`; DB 없음은 `FileNotFoundError`; OpenAI 오류는 호출자에게 전달 |
| 안전 규칙 | 제공된 DB만 근거로 답변, 기본금리와 최고 우대금리 구분, 우대조건 확인 필요 및 교육용 성격을 안내 |

### 직접 실행 기능

웹 서버 없이 12개월 예금의 고금리 상품 3개 설명 질문을 고정 조건으로 시험한다.

## 3.5 `app.py` — FastAPI 웹 애플리케이션

### 목적

금융상품 검색 화면을 렌더링하고, 검색 API와 AI 챗봇 API를 제공한다.

### 초기화

- `app = FastAPI()`로 애플리케이션을 생성한다.
- 프로젝트 디렉터리를 Jinja 템플릿 경로로 사용한다.
- HTML 템플릿 자동 이스케이프를 활성화한다.

### 함수 및 endpoint 명세

#### `read_products(kind, keyword, term, sort)`

`finance_db.search()`를 호출하는 내부 위임 함수다. DB 파일이 없으면 HTTP 503과 `먼저 save_db.py를 실행하세요.` 메시지를 반환하도록 `HTTPException`으로 변환한다.

#### `GET /health`

| 입력 | 없음 |
| 반환 | `{ "status": "ok" }` |
| 용도 | 서버 생존 확인 |

#### `GET /api/products`

쿼리 파라미터 `kind`, `keyword`, `term`, `sort`를 받아 `read_products()` 결과를 JSON으로 반환한다. 기본값은 각각 빈 문자열, 빈 문자열, 0, `max`다.

#### `GET /`

동일한 검색 파라미터로 상품을 조회하고 `index.html`을 렌더링한다. 검색 조건과 상품 수 카드를 템플릿에 전달한다.

#### `POST /api/chat`

요청 body는 `ChatRequest` 모델로 검증한다.

```json
{
  "message": "12개월 예금 중 금리가 높은 상품을 설명해 줘",
  "kind": "예금",
  "keyword": "",
  "term": 12,
  "sort": "max"
}
```

| 검증/처리 | 명세 |
|---|---|
| `message` | 1~1000자; 앞뒤 공백 제거 후 빈 문자열이면 400 |
| `keyword` | 최대 200자 |
| `term` | 0 이상 정수 |
| 성공 응답 | `{ "answer": "AI 답변 문자열" }` |
| DB 없음 | HTTP 503 |
| OpenAI 또는 런타임 오류 | HTTP 503; 세부 오류 본문은 브라우저에 노출하지 않음 |

### 제약사항

- `/api/products`와 `/`의 쿼리 파라미터는 챗 요청 모델만큼 엄격하게 범위 검증하지 않는다.
- AI 요청은 요청마다 DB를 다시 조회한다.
- AI 기능은 `OPENAI_API_KEY`와 준비된 `finance.db`가 모두 필요하다.

## 3.6 `notion_lab.py` — Notion 회원 데이터베이스 CRUD 실습

### 목적

Notion REST API에 인증하고 회원 데이터베이스의 Data Source를 조회한 뒤, 회원 등록·목록 조회·추천결과 수정 기능을 CLI로 제공한다.

### 공통 API 함수: `call(method, path, **kwargs)`

Notion API 기본 URL과 공통 헤더를 붙여 HTTP 요청을 보낸다.

- timeout: 30초
- HTTP 429 발생 시 `Retry-After`만큼 대기 후 동일 요청 1회 재시도
- 비성공 응답은 상태 코드와 응답 본문을 출력한 뒤 HTTP 예외 발생
- 성공 응답 후 0.35초 대기
- 응답 JSON 반환

### 함수 명세

#### `source_id()`

`NOTION_MEMBER_DB_ID`의 데이터베이스를 조회하고 `data_sources`가 정확히 1개인지 검증한다. 단일 Data Source의 ID를 반환하며, 여러 개이면 `RuntimeError`를 발생시킨다.

#### `members(sid)`

`POST /data_sources/{sid}/query`를 사용하여 회원 페이지를 조회한다. 페이지 크기 100으로 시작하고 `has_more` 및 `next_cursor`를 사용해 모든 페이지를 수집한다. 반환값은 `object == "page"`인 Notion 페이지 객체 리스트다.

#### `name_of(page)`

페이지의 `이름` Title 속성에 포함된 여러 `plain_text` 조각을 이어 붙여 회원명을 반환한다.

#### `add_member(sid, name, age, product_type, preference)`

`POST /pages`로 Data Source 하위에 회원 페이지를 생성한다.

| Notion 속성 | 저장 형식 |
|---|---|
| `이름` | Title |
| `나이` | Number |
| `상품유형(적금/예금)` | Select: `적금` 또는 `예금` |
| `희망상품 조건` | Rich Text |

#### `update_member(page_id, text)`

`PATCH /pages/{page_id}`로 `추천결과` Rich Text 속성만 갱신한다. 이름·나이·상품유형·희망조건은 변경하지 않는다.

### CLI 명령: `main()`

실행 형식은 `python notion_lab.py [check|add|list|update]`다. 인자가 없으면 대화형으로 명령을 입력받는다.

| 명령 | 동작 |
|---|---|
| `check` | 회원 DB의 Data Source ID를 확인하고 `NOTION_PAGE_ID` 보고서 페이지를 조회하여 읽기 연결을 확인 |
| `add` | 실습회원 A/B/C를 등록. 같은 이름이 이미 있으면 중복 등록하지 않음 |
| `list` | 모든 회원의 이름, 나이, 상품유형, 희망조건, 추천결과, 페이지 ID를 콘솔 출력 |
| `update` | 이름이 `실습회원 A`인 회원이 정확히 1명일 때 추천결과를 `API 연동 테스트 성공`으로 갱신 |

### 제약사항

- Notion 데이터베이스 속성명이 코드와 정확히 일치해야 한다.
- `update`는 일반적인 회원 ID 입력 기능이 아니라 특정 실습회원 1명에 대한 테스트 기능이다.
- API 호출 오류는 전역 처리하지 않고 예외를 상위 호출자 또는 콘솔로 전달한다.

## 3.7 `recommend.py` — Notion 회원별 GPT 금융상품 추천

### 목적

Notion에 저장된 실습 회원의 상품유형·희망조건을 읽고, SQLite 상품 후보를 GPT에 전달하여 교육용 추천 결과를 만든 뒤 Notion 상세 페이지와 회원 레코드에 저장한다.

### 함수 명세

#### `search_products(product_type)`

`finance.db`에서 지정 상품유형의 모든 금리 옵션을 상품 기본 정보와 조인하여 조회한다. 금융회사명, 상품명, 가입대상, 우대조건, 기간, 기본금리, 최고 우대금리, 금리 유형, 적립 유형을 반환한다. 정렬 순서는 금융회사·상품·기간·금리 유형·적립 유형이다.

DB 파일이 없으면 `RuntimeError`를 발생시킨다.

#### `recommend(client, age, product_type, preference, rows)`

회원 나이, 상품유형, 자연어 희망조건, SQL 조회 결과를 GPT에 전달한다.

- 모델: `OPENAI_MODEL`, 기본 `gpt-4o-mini`
- 출력 최대 토큰: 1200
- 최대 추천 후보: 3개
- 결과에 은행명, 상품명, 기간, 기본금리, 최고 우대금리, 추천 이유, 유의사항 포함 요청
- 정확히 일치하는 조건이 없으면 유사 후보 및 확인 필요 표시
- 없는 정보를 생성하지 않으며 교육용 예시임을 명시
- 완료 상태이면서 비어 있지 않은 응답만 반환

#### `create_detail(page_id, name, product_type, preference, text)`

회원 페이지 하위에 Notion 상세 페이지를 생성한다.

- 제목 형식: `{회원명} {상품유형} 추천 - YYYY-MM-DD HH:MM:SS`
- 본문: 상품유형, 희망조건, GPT 추천 결과
- 본문은 1000자 단위 paragraph block으로 분할
- 생성된 페이지 URL 반환

#### `save_link(page_id, url)`

회원 페이지의 `추천결과` 속성에 `추천 상세 보기`라는 링크 텍스트와 상세 페이지 URL을 저장한다.

### 직접 실행 기능: `main()`

1. OpenAI 클라이언트를 생성한다.
2. `실습회원 A`, `실습회원 B`, `실습회원 C`만 대상으로 순회한다.
3. 나이가 없거나 상품유형이 `예금`·`적금`이 아니면 건너뛴다.
4. 희망조건이 비어 있으면 `특별한 희망 조건 없음`으로 대체한다.
5. SQLite 후보가 없으면 건너뛴다.
6. GPT 추천 생성 → Notion 상세 페이지 생성 → 회원 페이지 링크 저장 순서로 처리한다.

### 제약사항

- 대상 회원 이름이 하드코딩되어 있다.
- 실행을 반복하면 새로운 상세 페이지와 링크가 다시 생성될 수 있다. 기존 링크나 중복 추천을 확인하는 로직은 없다.
- 회원별 처리 중 오류에 대한 보상 트랜잭션이나 재개 지점은 없다.
- 실제 금융 자문이 아닌 교육용 추천으로만 사용한다.

## 4. 파일 간 인터페이스 및 실행 순서

| 순서 | 실행 | 산출물/효과 |
|---|---|---|
| 1 | `python fss_api.py` | `fss_sample.json` 또는 `fss_deposit.json` 생성 |
| 2 | `python save_db.py` | `finance.db` 생성 또는 전체 교체 |
| 3 | `uvicorn app:app --reload` | 웹 대시보드 및 REST endpoint 제공 |
| 4 | `python notion_lab.py add` | 실습 회원 3명 등록 |
| 5 | `python recommend.py` | GPT 추천 상세 페이지 생성 및 회원 링크 저장 |

### 의존 관계

- `app.py` → `finance_db.py`, `ai_chat.py`
- `ai_chat.py` → `finance_db.py`
- `recommend.py` → `notion_lab.py`, `finance.db`, OpenAI API
- `save_db.py` → FSS 원천 JSON
- `fss_api.py` → FSS API, `.env`
- `notion_lab.py` → Notion API, `.env`

## 5. 공통 오류 및 운영 요구사항

### 필수 준비물

- Python 가상환경 및 의존 패키지: FastAPI, Uvicorn, Jinja2, Pydantic, OpenAI, HTTPX, python-dotenv
- FSS 인증키 및 정상 응답 JSON
- AI 기능 사용 시 OpenAI API 키
- Notion 기능 사용 시 Integration 권한, 토큰, 회원 DB ID, 보고서 페이지 ID

### 오류 대응 기준

| 상황 | 현재 동작 |
|---|---|
| `finance.db` 없음 | 웹 검색/챗봇은 503; `recommend.py`는 RuntimeError |
| FSS 인증키 없음 | `RuntimeError` |
| FSS API HTTP/내부 오류 | 일반화된 `RuntimeError` |
| Notion 429 | Retry-After 기반 1회 재시도 |
| OpenAI 키 없음 | 챗봇은 503으로 변환; 추천 실행은 상위 예외로 종료될 수 있음 |
| Notion 속성 누락 | KeyError 등 원래 예외로 종료될 수 있음 |

### 기능상 확인이 필요한 항목

1. `sort`는 `base` 외 모든 값이 최고 우대금리순으로 처리되므로, 허용값 검증이 필요한 경우 API 입력 검증을 추가해야 한다.
2. 웹의 상품 수 카드는 상품 수, 검색 결과 표는 금리 옵션 수를 표시하므로 화면 문구를 유지해야 한다.
3. `recommend.py`는 동일 회원을 매번 새로 추천하고 상세 페이지를 추가하므로, 운영 전 중복 실행 방지 정책이 필요하다.
4. Notion API 버전과 속성명은 실제 워크스페이스 스키마와 함께 점검해야 한다.
5. 현재 저장소에 자동화 테스트 파일은 확인되지 않으므로, FSS 응답 오류·빈 데이터·Notion 속성 누락·OpenAI 실패·중복 실행 시나리오에 대한 테스트가 별도로 필요하다.

## 6. 기능 완료 기준

- FSS 예금·적금 응답을 각각 JSON으로 저장할 수 있다.
- 두 JSON을 검증하고 `finance.db`의 상품·옵션 테이블로 적재할 수 있다.
- 웹 화면에서 유형·키워드·기간·정렬 조건으로 상품을 검색할 수 있다.
- 검색 결과 기반 질문에 대해 AI 답변을 반환할 수 있다.
- Notion 연결 확인, 회원 등록, 회원 목록 조회, 추천결과 수정이 동작한다.
- 회원별 GPT 추천 결과를 Notion 상세 페이지와 회원 페이지 링크에 저장할 수 있다.
