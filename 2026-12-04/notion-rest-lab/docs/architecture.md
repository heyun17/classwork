# STEP 00-6 — AWS 아키텍처 설계 및 서비스 분리

## 1. 설계 원칙 및 범위

- 초기 비용을 최소화하되 향후 인프라 재구축을 최소화한다.
- Web과 AI를 독립 배포·운영하고 AI 장애가 일반 검색에 영향을 주지 않게 한다.
- 현재 설계는 STEP 01의 EC2 2대, Docker 2개, S3, SQLite를 목표로 한다. AWS 리소스는 아직 생성하지 않는다.
- STEP 02에서 ECR/GitHub Actions/SSM 기반 배포, STEP 03에서 Cron 자동화 및 RDS PostgreSQL 전환을 계획한다.
- NAT Gateway, ALB 및 Kubernetes는 현재 구축 범위에서 제외한다.

## 2. 목표 AWS 아키텍처

```mermaid
flowchart TB
  U[실습자 PC / localhost:8000]
  subgraph REGION[서울 리전 ap-northeast-2]
    SSM[AWS Systems Manager / Session Manager]
    ECR[Amazon ECR / finance-web, finance-ai]
    S3[(비공개 Amazon S3 / SQLite 스냅샷)]
    subgraph VPC[VPC 10.0.0.0/16]
      IGW[Internet Gateway]
      EP[S3 Gateway Endpoint]
      subgraph AZA[AZ ap-northeast-2a]
        subgraph WS[Public Web Subnet 10.0.10.0/24]
          W[Web EC2 / Web-SG / IAM Role]
          WC[Web Docker / FastAPI 8000]
          WDB[(Web SQLite / 읽기 전용)]
          W --- WC
          WC --- WDB
        end
        subgraph AS[Public AI Subnet 10.0.20.0/24]
          A[AI EC2 / AI-SG / IAM Role]
          AC[AI Docker / FastAPI 8001]
          ADB[(AI SQLite / 읽기·쓰기)]
          A --- AC
          AC --- ADB
        end
      end
    end
  end
  F[금융감독원 API]
  O[OpenAI API]
  N[Notion API]
  U <-->|인증된 SSM 세션 / 포트 전달| SSM
  W <-->|HTTPS 443 / SSM Agent 시작 연결| SSM
  A <-->|HTTPS 443 / SSM Agent 시작 연결| SSM
  WC -->|HTTP TCP 8001 / AI private IP| AC
  W -->|HTTPS 443 / 이미지 Pull| ECR
  A -->|HTTPS 443 / 이미지 Pull| ECR
  ADB -->|AI 호스트 업로드| EP
  EP <-->|HTTPS 443 / 객체 접근| S3
  EP -->|Web 호스트 다운로드| WDB
  AC -->|HTTPS 443| IGW
  IGW --> F
  IGW --> O
  IGW --> N
```

SSM/ECR 및 외부 API의 인터넷 통신은 현재 IGW와 각 EC2의 퍼블릭 IPv4를 사용한다(SSM/ECR의 리전 서비스 엔드포인트 이용). S3 트래픽은 Gateway Endpoint의 라우트로 처리한다. 위 그림은 논리적 요청/데이터 흐름이며 SSM 세션의 EC2 측 연결은 Agent에서 시작한다. Web과 AI 사이 요청은 프라이빗 IP를 사용한다. S3에서 SQL을 직접 실행하지 않는다.

### 네트워크 주소 계획

| 용도 | AZ 2a | AZ 2c | 초기 구축 |
| --- | --- | --- | --- |
| Web | 10.0.10.0/24 | 10.0.11.0/24 | 2a만 |
| AI | 10.0.20.0/24 | 10.0.21.0/24 | 2a만 |
| DB | 10.0.30.0/24 | 10.0.31.0/24 | 예약 |
| 네트워크 인프라 | 10.0.40.0/24 | 10.0.41.0/24 | 예약 |

VPC(Virtual Private Cloud), CIDR(Classless Inter-Domain Routing), AZ(Availability Zone) 기준. 각 퍼블릭 서브넷은 별도의 라우팅 테이블에 연결한다. 초기에는 동일 AZ에 배치하여 AZ 간 데이터 전송 비용을 피하고, 서버별 라우팅 변경의 영향 범위를 분리한다.

| 라우팅 테이블 | 연결 | 기본 경로 |
| --- | --- | --- |
| RT-Main | 기본 정책 | 10.0.0.0/16 local |
| RT-Web | Web 2a | local, 0.0.0.0/0 → IGW, S3 prefix list → Gateway Endpoint |
| RT-AI | AI 2a | local, 0.0.0.0/0 → IGW, S3 prefix list → Gateway Endpoint |
| RT-DB (향후) | DB 서브넷 | local |

S3 Gateway Endpoint는 자체 시간당 비용이 없는 방식으로 선택했다. 단, S3 저장·요청과 EC2, IPv4 및 데이터 전송 등 실제 사용 비용은 발생할 수 있다. 예약된 주소 대역에는 지금 리소스를 생성하지 않는다. 기존 EC2를 다른 AZ로 이동할 때는 신규 인스턴스 배포가 필요하다. 동일 서브넷의 퍼블릭/프라이빗 전환은 라우팅 및 인터넷 접근 경로 변경을 통해 가능하나 기존 연결은 중단될 수 있으므로 먼저 대체 경로를 준비한다.

## 3. 통신 및 접근 제어

| 출발지 | 목적지 | 포트/프로토콜 | 권한 |
| --- | --- | --- | --- |
| 실습자 PC | Web | SSM 포트 전달 / 8000 | 승인된 IAM 사용자·역할 |
| Web EC2 | AI EC2 | HTTP TCP 8001 | Web-SG → AI-SG |
| Web EC2 호스트 | S3 | HTTPS 443 | 지정 객체 GetObject |
| AI EC2 호스트 | S3 | HTTPS 443 | 지정 객체 PutObject |
| AI EC2 | FSS/OpenAI/Notion | HTTPS 443 | 아웃바운드 허용 및 API 인증 |
| 두 EC2 | ECR | HTTPS 443 | 이미지 Pull |
| 두 EC2 | SSM | HTTPS 443 | SSM Agent 및 인스턴스 IAM 역할 |

| SG | 방향 | TCP 포트 | 대상 |
| --- | --- | --- | --- |
| Web-SG | Inbound | 없음 | 없음 |
| Web-SG | Outbound | 8001 | AI-SG |
| Web-SG | Outbound | 443 | 0.0.0.0/0 |
| AI-SG | Inbound | 8001 | Web-SG |
| AI-SG | Outbound | 443 | 0.0.0.0/0 |

SG(Security Group)는 Stateful이므로 허용된 연결의 응답 트래픽은 반대 방향 규칙을 따로 추가하지 않아도 된다. 모든 EC2의 SSH(Secure Shell) 22번은 개방하지 않는다. 일반 사용자에게 Web 8000번을 공개하는 대신 SSM(Systems Manager) Port Forwarding을 이용한다. 실제 공개 서비스로 확장할 때 별도의 HTTPS 진입점과 보안 정책을 설계한다. 443 아웃바운드의 대상은 모든 IPv4 주소이며 특정 외부 API만 허용하는 정책은 아니다. 초기 패키지 설치에 HTTP 80 등이 필요할 경우 사용 저장소를 확인하여 별도 검토한다.

### IAM(Identity and Access Management)

| 권한 | Web 역할 | AI 역할 |
| --- | --- | --- |
| SSM 관리 | 허용 | 허용 |
| ECR 인증 및 서비스별 이미지 Pull | 허용 | 허용 |
| S3 지정 스냅샷 객체 다운로드 | 허용 | 불허 |
| S3 지정 스냅샷 객체 업로드 | 불허 | 허용 |
| S3 객체 삭제 | 불허 | 불허 |
| AWS 리소스 생성·삭제 | 불허 | 불허 |

실제 역할·버킷명·객체 경로는 STEP 01/02에서 설정한다. 예시 키 `snapshots/finance.db`로 GetObject/PutObject 범위를 제한하고, ECR 인증 토큰은 필요한 범위의 계정 권한으로 설정한다. 필요 시 검증에 필요한 객체 메타데이터 조회·암호화 권한도 검토한다. S3 공개 접근 차단을 유지하고, 인증정보는 AI 서버에만 배치한다. S3 버전 관리와 수명 주기 정책은 채택하되 비현재 버전 보관 기간은 운영 비용과 복구 요구를 고려해 추후 확정한다.

## 4. 데이터 운영 정책

- AI만 FSS 수집 및 SQLite 갱신을 수행한다. Web은 로컬 스냅샷을 읽기 전용으로 조회한다.
- 초기 수동 수집·동기화를 검증하며 이후 하루 1회 갱신을 자동화한다.
- 예금·적금 두 수집 모두 성공했을 때만 새 DB를 적재한다. 실패한 회차의 일부 파일을 이전 회차 파일과 섞어 적재하지 않는다.
- 기존 코드의 두 CLI 수집은 개별 실행이므로 현재는 실습자가 두 실행 결과를 확인한다. 회차·동시 실행·완료 여부 검증과 자동 수집은 향후 운영 스크립트의 책임이다.
- DB 적재는 트랜잭션으로 수행하며 오류 시 롤백한다.
- AI 호스트에서 일관된 SQLite 스냅샷을 생성한다(예: SQLite backup API). `PRAGMA integrity_check`가 `ok`이고 `PRAGMA foreign_key_check`가 빈 결과이며 상품과 옵션 데이터가 정상인지 확인한다.
- 호스트 AWS CLI(Command Line Interface)로 검증된 스냅샷을 비공개 S3 버킷에 업로드한다. Web은 객체를 임시 파일로 다운로드하고 같은 파일시스템에서 검증 후 원자적으로 교체한다. 파일 단위가 아니라 데이터 디렉터리 전체를 컨테이너에 마운트한다.
- 업로드·다운로드 및 검증 실패 시 마지막 정상 DB를 유지하며 오류와 갱신 실패를 기록한다. 기존 파일을 먼저 삭제하지 않는다.
- 마지막 수집 성공 시간·스냅샷 버전·동기화 여부를 운영 메타데이터/로그에 기록한다. 두 서버의 적용 시점이 다를 수 있으므로 일시적 버전 차이가 존재할 수 있다.
- 이 S3 동기화 및 운영 로그 기능은 STEP 01/03에서 호스트 스크립트로 구현한다. 이번 리팩토링에는 S3 SDK 또는 Cron을 추가하지 않았다.

## 5. 로컬 서비스 및 코드 변경

```mermaid
flowchart LR
  B[브라우저] --> W[Web FastAPI :8000]
  W -->|POST /api/chat| A[AI FastAPI :8001]
  W -->|읽기 전용| DB[(data/finance.db)]
  A -->|읽기 전용 조회| DB
  J[AI 수집/적재 CLI] -->|갱신| DB
  A --> O[OpenAI API]
  R[AI Notion 추천 CLI] --> DB
  R --> O
  R --> N[Notion API]
  J --> F[FSS API]
```

| 원본 | 변경 후 | 이유 |
| --- | --- | --- |
| app.py | web/app.py + ai/app.py | 독립 HTTP 서비스, AI 장애 격리 |
| index.html | web/index.html | 원본 HTML 유지 |
| finance_db.py | shared/finance_db.py | 공통 SQL 및 읽기 전용 연결 |
| ai_chat.py | ai/ai_chat.py | 기존 GPT 처리 유지 및 공통 경로 사용 |
| fss_api.py | ai/fss_api.py | 동일 JSON 파일명, 경로 통일 및 임시 파일 교체 |
| save_db.py | ai/save_db.py | DB_PATH 사용, 명시적 트랜잭션 |
| recommend.py | ai/recommend.py | 기존 Notion 추천 흐름 유지 및 읽기 전용 조회 |
| notion_lab.py | ai/notion_lab.py | AI 전용 설정, 호출 시 토큰 검증, 외부 오류 본문 비노출 |
| 신규 | ai/settings.py, shared/paths.py, shared/contracts.py | 비밀정보/경로/계약 관리 |

기존 HTML의 `/api/chat` 요청 경로와 요청/응답 데이터 형식을 유지한다. 로컬에서는 두 서비스가 동일 DB를 조회한다. AWS에서는 각각 별도 파일을 지정한다. Web에는 OpenAI SDK(Software Development Kit), Notion 인증정보, AI 모듈 import가 없다. 두 서비스의 requirements.txt를 분리하며 프로젝트 루트에서 각 Docker 이미지를 빌드할 수 있도록 `shared/`를 공통 빌드 컨텍스트에 둘 수 있다. Dockerfile은 STEP 01에서 작성한다.

## 6. API 계약 및 설정

`POST /api/chat` 요청:

```json
{"message":"금리가 높은 상품 3개를 설명해 줘.","kind":"예금","keyword":"","term":12,"sort":"max"}
```

성공 응답: `{"answer":"실제 GPT 응답 문자열"}`. 기존 GET `/`, `/api/products`, `/health`는 Web에 유지하고 AI에 별도 `/health`를 둔다. health는 프로세스 생존 확인이며 DB나 OpenAI 전체 정상 상태를 보장하지 않는다.

| 상황 | HTTP 상태 |
| --- | --- |
| 정상 | 200 |
| 공백 질문 | 400 |
| 형식 검증 실패 | 422 |
| AI 연결 실패·비정상 응답 | 502 |
| AI/DB 사용 불가 | 503 |
| Web→AI 네트워크 타임아웃 | 504 |

AI의 기존 OpenAI timeout 30초, Web의 HTTP timeout 60초를 사용한다. Web의 자동 재시도는 하지 않는다. 기존 AI 모듈의 모델/프롬프트/출력 제한과 추천 모듈의 retry 설정은 유지했다. httpx timeout은 네트워크 단계별 제한으로 전체 요청 완료 시간의 절대 상한과 동일하지 않다. 외부 서비스의 세부 오류 또는 인증정보는 브라우저에 공개하지 않는다.

| 환경변수 | Web | AI |
| --- | --- | --- |
| DB_PATH | O | O |
| AI_SERVER_URL | O | X |
| OPENAI_API_KEY, OPENAI_MODEL | X | O |
| FSS_API_KEY | X | O |
| NOTION_TOKEN, NOTION_MEMBER_DB_ID, NOTION_PAGE_ID | X | O |

## 7. 후속 단계 및 검증

STEP 01은 동일 소스와 requirements.txt를 사용하여 두 컨테이너를 배포하고 S3로 SQLite 파일을 전달한다. STEP 02는 이미지 저장소·배포 자동화를 적용한다. STEP 03은 주기적 수집 자동화와 RDS(Relational Database Service) PostgreSQL로 전환하여 두 서비스가 공통 DB를 조회하도록 한다. RDS용 DB 서브넷은 서로 다른 두 AZ에 확보한다. DB 연결·SQL 변경은 그 단계에서 진행한다.

자동화 테스트 결과는 [test-results.md](test-results.md)에 기록한다. 실제 로컬 OpenAI 호출 및 AI 프로세스 종료·복구 실험은 실습자가 수행한다. 추천 내용의 정확성 개선, 사용자 인증, 실제 운영 모니터링, S3 자동화는 이번 리팩토링 범위 밖이다.
