# STEP 00-6 — 리팩토링 검증 결과

검증 환경: Linux, Python 3.13.5, FastAPI 0.128.2, HTTPX 0.28.1, Uvicorn 0.48.0, Pydantic 2.13.5. Windows 3.12 실습 환경 및 AWS 배포는 아직 검증하지 않았다.

실제 OpenAI SDK가 이 검증 환경에 설치되어 있지 않았고 패키지 설치 시도도 성공하지 못했다. SDK의 최소 인터페이스를 테스트 과정에서만 모의 구현했다. 이는 제품 코드나 배포 의존성에 포함되지 않는다. 실제 OpenAI/FSS/Notion API 요청, Notion 변경, 사용자 인증키 열람, AWS 리소스 생성은 하지 않았다.

## 1. 자동화 테스트 (15/15 통과)

실행: `python -m unittest discover -s tests -v`

| 항목 | 결과 |
| --- | --- |
| Web 검색 및 HTML 렌더링 | PASS |
| Web 독립 import (AI/OpenAI/dotenv 미사용) | PASS |
| AI 직접 호출 및 Web HTTP 중계 계약 (모의 응답) | PASS |
| AI 연결 실패 및 복구 (모의 통신) | PASS |
| AI 연결 타임아웃 및 자동 재시도 없음 | PASS |
| AI 비정상 응답 처리 및 상세 오류 비노출 | PASS |
| 요청 데이터 검증 | PASS |
| OpenAI/Notion 키 누락에 따른 기능 격리 | PASS |
| OpenAI 예외 발생 시 브라우저 오류 비노출 | PASS |
| DB 파일 누락 시 빈 DB 생성 방지 | PASS |
| SQLite 읽기 전용 연결 | PASS |
| 반복 적재 및 중복 기본키 오류 시 롤백 | PASS |
| 잘못된 JSON 응답 시 기존 DB 보존 | PASS |
| FSS 요청·응답 처리 (모의 API) | PASS |
| Notion 추천 흐름 및 요청 형식 (모의 API) | PASS |

테스트는 임시 데이터베이스를 사용한다. 실제 키가 없어도 실행할 수 있지만 실제 SDK가 설치된 환경에서 테스트하는 것이 권장된다.

## 2. 원본 보존 및 회귀 검사

- `python -m compileall -q web ai shared`: PASS.
- 원본 코드와 리팩토링 후 SQL 검색 결과 비교: 유형 3가지와 필터·정렬 조합 4가지, 총 12가지 모두 동일.
- 원본 HTML, `finance.db`, 예금·적금 JSON: 4개 파일 모두 바이트 단위 동일성 검사 통과.
- 원본 상품 수: 예금 40, 적금 60 유지.
- 원본 ZIP은 수정하지 않았다.

## 3. 독립 프로세스 통합 실험

두 Uvicorn 프로세스를 실제로 실행하고 로컬 loopback HTTP를 사용했다. 포트는 격리된 검증용 포트를 사용했으며 OpenAI SDK 대신 임시 테스트용 모듈로 모의 답변을 생성했다. 테스트용 모듈은 최종 ZIP에 포함되지 않는다.

| 실험 | 결과 |
| --- | --- |
| Web 및 AI 별도 프로세스 기동 | PASS |
| Web HTML/DB 조회 및 AI 직접·중계 HTTP 응답 | PASS (GPT 모의 응답) |
| AI 프로세스 종료 후 Web 검색·health 유지 | PASS |
| AI 프로세스 종료 후 Web 챗봇 오류 상태 502 | PASS |
| AI 재기동 후 Web 프로세스 재시작 없이 챗봇 복구 | PASS (GPT 모의 응답) |

## 4. 미검증 및 후속 작업

- Windows에서 실제 가상환경 패키지 설치와 두 서비스의 실행.
- 실제 API 키를 사용한 GPT 응답 및 DB 근거 확인. 자동화 테스트의 모의 응답은 실제 AI 답변의 정확성을 보증하지 않는다.
- 실제 FSS 수집 및 Notion 조회/변경. 기존 기능의 코드는 보존했으며 호출 형식을 모의 테스트했다.
- S3 스냅샷 전달, EC2·IAM·SG·SSM·ECR 구성은 STEP 01/02에서 검증한다.
- FSS의 두 CLI 수집은 개별 실행이므로 실패 회차의 오래된 JSON을 섞지 않도록 직접 확인한다. 자동화된 수집 회차 검증, 파일 무결성 검사/동기화 스크립트, 버전 보관·모니터링 정책 실행은 후속 단계에서 구현한다.
- requirements.txt는 서비스별 호환 버전 범위로 분리했으나 완전한 버전 잠금 및 깨끗한 Windows 설치는 미검증 상태이다.

교안의 STEP 00-6 6번 리팩토링과 오프라인/모의 통합 검증은 완료했다. 7번 실제 로컬 API 검증과 8번 최종 실습 리뷰는 실습자의 실행 결과를 확인한 뒤 완료한다.
