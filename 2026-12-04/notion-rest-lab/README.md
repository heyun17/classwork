# notion-rest-lab — STEP 00-6

금융감독원(FSS) 예금·적금 데이터 검색, OpenAI 챗봇, Notion 회원 추천을 Web/AI 서비스로 분리한 교육용 프로젝트다. 기존 HTML, 원천 JSON 및 SQLite 파일을 보존했다.

- `web/`: 검색 화면, 금융상품 조회, AI HTTP 요청 중계 (8000)
- `ai/`: 실제 GPT 응답, FSS 수집, DB 적재, Notion 회원 관리·추천 (8001)
- `shared/`: 검색 모듈, 경로 설정, 공통 JSON 계약
- `data/`: 실습용 금융상품 데이터 (Git 및 Docker 이미지 제외)
- `tests/`: 외부 호출 없이 실행하는 자동화 테스트
- `docs/architecture.md`: 확정한 AWS 설계 및 향후 운영 정책
- `docs/test-results.md`: 검증 결과 및 미검증 범위

## 1. Windows PowerShell 준비

이 ZIP은 기존 프로젝트를 덮어쓰지 말고 별도 경로에 풀어 실행한다. `notion-rest-lab` 폴더가 프로젝트 루트다. Python 3.12 이상을 사용한다. 기존 가상환경을 그대로 활성화해도 되며, 새로 만들 경우 아래 명령을 사용한다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r web/requirements.txt -r ai/requirements.txt
python -m compileall -q web ai shared
```

PowerShell 실행 정책 오류가 발생하는 경우 해당 세션에서만 허용한다.

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

기존 프로젝트의 `.env`를 직접 `ai/.env`에 안전하게 복사한다. 예를 들어 기존 경로가 그대로인 경우:

```powershell
Copy-Item -LiteralPath 'D:\OneDrive\#classes\December\1204\classwork\notion-rest-lab\.env' -Destination .\ai\.env
```

또는 `ai/.env.example`을 `ai/.env`로 복제한 후 실제 값은 직접 입력한다. Web에서는 `.env`를 읽지 않는다. AI에서는 기존 환경변수가 `ai/.env` 값보다 우선한다. 실제 키는 출력하거나 Git, Docker 이미지, 공유 ZIP에 포함하지 않는다.

`data/finance.db`와 두 JSON은 원본 ZIP의 파일을 그대로 포함했다. 정상 DB가 있는 상태에서는 재수집할 필요가 없다.

## 2. 서버 두 개 실행

두 터미널 모두 **새 프로젝트 루트**에서 같은 가상환경을 활성화한 상태로 실행한다. 각 PowerShell의 환경변수는 서로 독립적이다.

### 터미널 A — AI

```powershell
.\.venv\Scripts\Activate.ps1
$env:DB_PATH = (Resolve-Path .\data\finance.db).Path
python -m uvicorn ai.app:app --host 127.0.0.1 --port 8001
```

### 터미널 B — Web

```powershell
.\.venv\Scripts\Activate.ps1
$env:DB_PATH = (Resolve-Path .\data\finance.db).Path
$env:AI_SERVER_URL = 'http://127.0.0.1:8001'
python -m uvicorn web.app:app --host 127.0.0.1 --port 8000
```

새 가상환경을 만들지 않고 기존 가상환경을 쓰는 경우 두 터미널 모두 그 가상환경의 실제 Activate.ps1 경로를 사용한다.

| 주소 | 역할 |
| --- | --- |
| http://127.0.0.1:8000/ | 기존 대시보드 및 챗봇 |
| http://127.0.0.1:8000/docs | Web API 문서 |
| http://127.0.0.1:8001/docs | AI API 문서 |
| http://127.0.0.1:8000/health | Web 프로세스 상태 |
| http://127.0.0.1:8001/health | AI 프로세스 상태 |

`DB_PATH` 미설정 시 프로젝트 루트의 `data/finance.db`를 사용한다. 상대 DB 경로는 프로젝트 루트 기준이다. JSON은 DB와 같은 디렉터리에 저장하고 읽는다. `AI_SERVER_URL`의 기본값은 `http://127.0.0.1:8001`이다.

## 3. 기존 기능을 실행하는 새 명령

모든 명령은 프로젝트 루트에서 실행한다. 수집·추천은 실제 외부 API를 호출하므로 필요한 경우에만 직접 실행한다.

```powershell
# 상품 수집: 각각 적금, 예금을 입력
python -m ai.fss_api
python -m ai.fss_api
# 기존 DB 갱신: 두 JSON을 검증한 후 트랜잭션 안에서 적재
python -m ai.save_db
# AI 모듈 독립 실행(실제 GPT 호출)
python -m ai.ai_chat
# Notion 연결 확인 및 목록 조회
python -m ai.notion_lab check
python -m ai.notion_lab list
# Notion 등록 및 수정(실제 Notion 내용 변경)
python -m ai.notion_lab add
python -m ai.notion_lab update
# 회원 추천(실제 GPT 호출 및 Notion 페이지 생성·수정)
python -m ai.recommend
```

주의: 두 종류를 수집하는 CLI는 기존처럼 각각 수동 실행한다. 어느 한 종류의 수집이라도 실패했다면 `save_db` 및 S3 업로드를 실행하지 않는다. 기존 JSON 파일이 남아 있으면 `save_db`만으로 새 수집 성공 여부를 판별할 수 없다. 향후 STEP 03의 자동화에서는 두 수집 명령의 성공과 동일 수집 회차를 검증하고 진행해야 한다. `notion_lab update`는 실습회원 A의 기존 추천 링크를 테스트 문구로 덮어쓸 수 있다. 추천 재실행은 새 하위 페이지를 생성한다.

## 4. 로컬 검증 (교안 미션 07)

먼저 자동화 테스트를 수행한다. 테스트는 임시 DB, 모의 OpenAI·FSS·Notion 응답만 사용하며 실제 `.env`를 로딩하거나 사용자 데이터 파일을 변경하지 않는다.

```powershell
python -m unittest discover -s tests -v
```

### 정상 동작

터미널 A/B가 실행 중인 상태에서 세 번째 PowerShell로 확인한다.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8001/health
$r = Invoke-RestMethod 'http://127.0.0.1:8000/api/products?kind=예금&term=12'
$r | Select-Object deposit,saving
$r.rows.Count
```

원본 DB 기준 상품 수는 예금 40건, 적금 60건이다. 검색 결과 건수는 필터에 따라 달라진다.

1. Web 화면에서 예금/적금, 은행명, 12개월, 금리 정렬을 비교한다.
2. AI `/docs`의 `POST /api/chat`에서 아래 요청으로 직접 테스트한다.
3. Web 화면에서 예금 12개월 검색 후 같은 질문을 입력한다. AI 터미널에서 POST 요청을 확인한다.

```json
{
  "message": "현재 검색 결과에서 금리가 높은 상품 3개를 설명해 줘.",
  "kind": "예금",
  "keyword": "",
  "term": 12,
  "sort": "max"
}
```

AI 직접 호출과 Web 챗봇 호출은 실제 OpenAI API 비용이 발생한다. 모델 응답의 정확성도 DB와 비교해야 하며, 모의 테스트 성공이 실제 GPT 답변의 정확성을 보증하지 않는다.

### 장애 격리

1. 터미널 A에서 Ctrl+C로 AI만 종료한다.
2. Web에서 검색 및 `/health`가 정상인지 확인한다.
3. 챗봇을 전송하면 오류 안내가 나타나야 한다(서버 연결 실패 시 502).
4. 터미널 A에서 동일 AI 실행 명령으로 재시작한다.
5. Web 재시작 없이 챗봇이 복구되는지 확인한다.

| 실험 | 기대 결과 | 실제 결과 |
| --- | --- | --- |
| Web 검색 | 정상 | 실습자 기록 |
| AI API 직접 호출 | 실제 GPT 응답 | 실습자 기록 |
| Web 챗봇 | 실제 GPT 응답 | 실습자 기록 |
| AI 종료 후 Web 검색 및 health | 정상 | 실습자 기록 |
| AI 종료 후 챗봇 | 502 또는 오류 안내 | 실습자 기록 |
| AI 복구 후 챗봇 | Web 재시작 없이 복구 | 실습자 기록 |

## 5. 다음 단계 (STEP 01~03)

이번 실습에서는 Dockerfile, AWS 리소스, 배포 스크립트를 만들지 않는다. 다음 단계에서 프로젝트 루트를 Docker 빌드 컨텍스트로 사용하고 서비스별 코드와 `shared/`만 이미지에 포함한다. 호스트 데이터 디렉터리를 `/data`로 마운트하고 `DB_PATH=/data/finance.db`를 설정한다. Web은 읽기 전용, AI는 읽기·쓰기로 마운트한다. 서로 다른 EC2에서는 동일 파일을 공유하지 않으며 S3로 완료된 SQLite 스냅샷을 전달한다.
