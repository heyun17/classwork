# ============================================================
# Notion API를 이용한 회원 데이터베이스 연동 실습
# ============================================================
# 실습 목적
# 1. Python에서 Notion API 인증 및 연결
# 2. Notion 데이터베이스 조회
# 3. 회원 데이터 등록 및 조회
# 4. 기존 회원 데이터 수정
#
# 라이브러리 설치
# pip install httpx python-dotenv
#
# 실행 방법
# python -m ai.notion_lab
#
# 또는 명령어를 직접 지정하여 실행
# python -m ai.notion_lab check
# python -m ai.notion_lab add
# python -m ai.notion_lab list
# python -m ai.notion_lab update
#
# .env 파일 설정
# NOTION_TOKEN=노션_Integration_인증키
# NOTION_MEMBER_DB_ID=회원_데이터베이스_ID
# NOTION_PAGE_ID=보고서_페이지_ID
#
# Notion 회원 데이터베이스의 필수 속성
# 이름      : 제목(Title)
# 나이      : 숫자(Number)
# 상품유형(적금/예금) : 선택(Select) — 적금, 예금
# 희망상품 조건 : 텍스트(Rich Text) — 자유 입력
# 추천결과 : 텍스트(Rich Text) — 이후 상세 페이지 링크
#
# Notion Integration에 대상 데이터베이스와 페이지의
# 접근 권한이 부여되어 있어야 한다.
# ============================================================

import os                       # 환경변수 읽기
import sys                      # 명령줄 인자 읽기
import time                     # 실행 대기시간 설정
import httpx                    # HTTP API 요청 라이브러리
from ai.settings import load_ai_env  # AI 전용 .env 로딩


# ============================================================
# 01. 환경변수 및 API 기본 설정
# ============================================================

# .env 파일에 저장된 환경변수를 불러온다.
# 인증키를 소스코드에 직접 작성하지 않기 위해 사용한다.
load_ai_env()

# Notion REST API의 기본 주소
BASE = "https://api.notion.com/v1"

# 모든 API 요청에 공통으로 전달할 HTTP 헤더
def request_headers():
    # 인증정보는 실제 Notion 호출 시에만 요구한다.
    token = os.getenv("NOTION_TOKEN")
    if not token:
        raise RuntimeError("NOTION_TOKEN을 설정하세요.")
    return {
        "Authorization": "Bearer " + token,
        "Notion-Version": "2026-03-11"
    }


# ============================================================
# 02. 공통 API 호출 함수
# ============================================================
# API를 호출할 때마다 인증, 오류 처리, 대기시간 등을
# 반복 작성하지 않도록 하나의 함수로 정의한다.
#
# method : GET, POST, PATCH 등의 HTTP 요청 방식
# path   : API의 세부 요청 경로
# kwargs : JSON 데이터 등의 추가 요청 옵션
# ============================================================

def call(method, path, **kwargs):
    headers = request_headers()

    # Notion 서버에 HTTP 요청을 전송한다.
    # timeout=30 : 네트워크 작업의 타임아웃을 30초로 설정
    res = httpx.request(method, BASE + path,
                        headers=headers, timeout=30, **kwargs)

    # HTTP 429 : Too Many Requests
    # 짧은 시간 동안 너무 많은 API 요청을 보내면 발생한다.
    if res.status_code == 429:

        # 서버가 지정한 Retry-After 시간만큼 대기한다.
        # 해당 값이 없으면 기본 1초를 대기한다.
        time.sleep(float(res.headers.get("Retry-After", "1")))

        # 동일한 API 요청을 한 번 더 실행한다.
        res = httpx.request(method, BASE + path,
                            headers=headers, timeout=30, **kwargs)

    # HTTP 응답 상태가 성공(2xx)이 아닌 경우
    if not res.is_success:

        # HTTP 오류 상태 코드 출력
        print("HTTP", res.status_code)

        # 외부 오류 본문에는 민감 정보가 포함될 수 있으므로 출력하지 않는다.

        # 예외를 발생시켜 프로그램 실행을 중단한다.
        res.raise_for_status()

    # API 호출이 너무 빠르게 반복되지 않도록
    # 0.35초 동안 대기한다.
    time.sleep(0.35)

    # 서버에서 반환한 JSON 데이터를 Python 객체로 변환한다.
    return res.json()


# ============================================================
# 03. Data Source ID 조회
# ============================================================
# Database ID와 Data Source ID는 서로 다른 식별자이다.
#
# Database    : 데이터 소스를 포함하는 컨테이너
# Data Source : 회원 데이터와 속성을 관리하는 대상
#
# 회원 데이터를 조회하거나 등록하려면
# Data Source ID가 필요하다.
# ============================================================

def source_id():

    # 환경변수에서 회원 데이터베이스 ID를 가져온다.
    database_id = os.environ["NOTION_MEMBER_DB_ID"]

    # GET : 기존 데이터베이스의 정보를 조회한다.
    data = call("GET", f"/databases/{database_id}")

    # 데이터베이스에 포함된 데이터 소스 목록을 가져온다.
    sources = data["data_sources"]

    # 이번 실습에서는 데이터 소스가 하나인 DB만 사용한다.
    # 다른 데이터 소스에 잘못 접근하는 것을 방지하기 위함이다.
    if len(sources) != 1:
        raise RuntimeError("단일 데이터 소스인 실습용 DB를 사용하세요.")

    # 첫 번째 데이터 소스의 ID 반환
    return sources[0]["id"]


# ============================================================
# 04. 전체 회원 목록 조회 (Read)
# ============================================================
# Notion API는 한 번의 요청으로 전체 데이터를 반환하지
# 않을 수 있으므로 페이지네이션(Pagination)을 처리한다.
#
# Pagination : 많은 데이터를 여러 묶음으로 나누어 조회하는 방식
# ============================================================

def members(sid):

    # 한 번의 API 요청으로 최대 100개의 데이터를 요청한다.
    body = {"page_size": 100}

    # 조회한 전체 회원 데이터를 저장할 리스트
    rows = []

    # 모든 데이터를 가져올 때까지 반복한다.
    while True:

        # 데이터 소스에 저장된 회원 목록을 조회한다.
        # 조회 기능이지만 Notion API 규격에 따라 POST를 사용한다.
        result = call("POST", f"/data_sources/{sid}/query", json=body)

        # 반환된 데이터 중 page 객체만 리스트에 추가한다.
        # Notion 데이터베이스의 각 회원 행은 하나의 페이지이다.
        rows.extend(p for p in result["results"] if p["object"] == "page")

        # has_more가 False이면 더 이상 조회할 데이터가 없다.
        if not result["has_more"]:

            # 지금까지 수집한 전체 회원 목록을 반환한다.
            return rows

        # 다음 데이터 묶음을 조회하기 위한 시작 위치를 지정한다.
        body["start_cursor"] = result["next_cursor"]


# ============================================================
# 05. 회원 이름 추출
# ============================================================
# Notion의 제목(Title) 속성은 단순 문자열이 아니라
# 여러 텍스트 객체를 포함하는 리스트 형태이다.
#
# 따라서 plain_text 값을 하나의 문자열로 합쳐야 한다.
# ============================================================

def name_of(page):

    # join() : 여러 문자열을 하나의 문자열로 결합한다.
    return "".join(t["plain_text"]
                   for t in page["properties"]["이름"]["title"])


# ============================================================
# 06. 신규 회원 등록 (Create)
# ============================================================
# Notion 데이터베이스에 회원을 등록한다는 것은
# 데이터 소스 아래에 새로운 페이지를 생성하는 것이다.
#
# sid  : 데이터 소스 ID
# name : 회원 이름
# age  : 회원 나이
# product_type : 상품 유형 (적금 또는 예금)
# preference   : 희망상품 조건 (자연어)
# ============================================================

def add_member(sid, name, age, product_type, preference):

    # POST /pages : 새로운 페이지 생성
    return call("POST", "/pages", json={

        # 새로운 페이지가 등록될 데이터 소스 지정
        "parent": {
            "type": "data_source_id",
            "data_source_id": sid
        },

        # 데이터베이스의 각 속성에 저장할 값
        "properties": {

            # 이름 : Title 타입
            "이름": {"title": [{"text": {"content": name}}]},

            # 나이 : Number 타입
            "나이": {"number": age},

            # Select : 미리 생성한 적금 또는 예금 옵션 지정
            "상품유형(적금/예금)": {"select": {"name": product_type}},

            # Rich Text : 사용자가 원하는 조건을 자유롭게 입력
            "희망상품 조건": {
                "rich_text": [{"text": {"content": preference}}]
            }
        }
    })


# ============================================================
# 07. 기존 회원 정보 수정 (Update)
# ============================================================
# 기존 회원의 추천 결과를 수정한다.
#
# page_id : 수정할 회원 페이지의 고유 ID
# text    : 새롭게 저장할 추천 결과
# ============================================================

def update_member(page_id, text):

    # PATCH : 기존 데이터의 일부 속성을 변경하는 HTTP 방식
    return call("PATCH", f"/pages/{page_id}", json={

        "properties": {

            # 추천 결과 속성만 변경한다.
            # 이름과 나이 등의 다른 속성은 그대로 유지된다.
            "추천결과": {

                # Notion의 일반 텍스트 속성은 rich_text를 사용한다.
                "rich_text": [{"text": {"content": text}}]
            }
        }
    })


# ============================================================
# 08. 메인 프로그램
# ============================================================
# 사용자가 입력한 명령어에 따라
# 필요한 함수를 선택하여 실행한다.
# ============================================================

def main():

    # --------------------------------------------------------
    # 08-1. 사용자 메뉴 출력
    # --------------------------------------------------------

    print("========================================")
    print("       Notion 회원 관리 프로그램")
    print("========================================")
    print("check  : Notion API 연결 확인")
    print("add    : 실습용 회원 등록")
    print("list   : 전체 회원 목록 조회")
    print("update : 회원 추천 결과 수정")
    print("========================================")

    # --------------------------------------------------------
    # 08-2. 사용자 명령어 입력
    # --------------------------------------------------------
    # sys.argv : 명령줄에서 전달된 인자의 리스트
    #
    # python -m ai.notion_lab list
    # sys.argv[0] : notion_lab.py
    # sys.argv[1] : list
    # --------------------------------------------------------

    if len(sys.argv) == 2:

        # 명령줄에서 전달받은 명령어 사용
        cmd = sys.argv[1]

    elif len(sys.argv) == 1:

        # 명령줄 인자가 없으면 사용자에게 직접 입력받는다.
        cmd = input("check|add|list|update 중 하나를 입력하세요: ")

    else:

        # 명령줄 인자가 너무 많은 경우
        print("사용법: notion_lab.py check|add|list|update")
        return

    # strip() : 입력값의 앞뒤 공백 제거
    # lower() : 영문자를 소문자로 변환
    cmd = cmd.strip().lower()

    # 허용된 명령어인지 확인한다.
    # 잘못된 명령이면 불필요한 API 호출을 하지 않는다.
    if cmd not in ["check", "add", "list", "update"]:
        print("check|add|list|update 중 하나를 입력하세요.")
        return

    # 회원 데이터베이스의 Data Source ID 조회
    sid = source_id()


    # --------------------------------------------------------
    # 08-3. Notion API 연결 확인 (check)
    # --------------------------------------------------------
    # 인증키와 데이터베이스 ID가 정상적인지,
    # 보고서 페이지를 읽을 수 있는지 확인한다.
    # --------------------------------------------------------

    if cmd == "check":

        # 보고서 페이지 조회를 통해 읽기 권한을 확인한다.
        call("GET", "/pages/" + os.environ["NOTION_PAGE_ID"])

        print("회원 DB와 보고서 페이지 읽기 연결 성공")
        print("Data source ID:", sid)


    # --------------------------------------------------------
    # 08-4. 실습용 회원 등록 (add)
    # --------------------------------------------------------
    # 동일한 명령어를 반복 실행할 경우
    # 같은 이름의 회원이 중복 등록되지 않도록 처리한다.
    # --------------------------------------------------------

    elif cmd == "add":

        # 기존 회원의 이름을 집합(Set)으로 저장한다.
        # Set은 특정 값의 존재 여부를 확인하기에 효율적이다.
        existing = {name_of(p) for p in members(sid)}

        # 등록할 실습용 회원 데이터
        for name, age, product_type, preference in [
            ("실습회원 A", 23, "적금", "우대조건이 간단한 상품"),
            ("실습회원 B", 30, "예금", "1,000만원, 높은 금리"),
            ("실습회원 C", 45, "적금", "월 20만원, 6개월")
        ]:

            # 동일한 이름의 회원이 없는 경우에만 등록한다.
            if name not in existing:

                add_member(sid, name, age, product_type, preference)
                print(name, "등록 성공")

            # 이미 등록된 회원은 추가하지 않는다.
            else:

                print(name, "이미 존재")


    # --------------------------------------------------------
    # 08-5. 전체 회원 목록 조회 (list)
    # --------------------------------------------------------
    # 데이터베이스에 저장된 회원 정보를 출력한다.
    # --------------------------------------------------------

    elif cmd == "list":

        # 전체 회원 목록을 가져와 한 명씩 처리한다.
        for p in members(sid):

            # 회원의 모든 속성을 조회한다.
            props = p["properties"]
            age = props["나이"]["number"]

            # Select 속성이 비어 있으면 None이 반환된다.
            selected = props["상품유형(적금/예금)"]["select"]
            product_type = selected["name"] if selected else "미선택"

            # Rich Text의 텍스트 객체들을 문자열로 결합한다.
            preference = "".join(t["plain_text"]
                                 for t in props["희망상품 조건"]["rich_text"])
            result = "".join(t["plain_text"]
                             for t in props["추천결과"]["rich_text"])

            # 페이지 ID는 회원별 상세 페이지 생성에 사용한다.
            print(name_of(p), age, product_type, preference, result, p["id"])


    # --------------------------------------------------------
    # 08-6. 특정 회원의 추천 결과 수정 (update)
    # --------------------------------------------------------
    # 향후 GPT API에서 생성한 추천 결과를
    # Notion 데이터베이스에 저장하기 위한 기능이다.
    #
    # 현재는 API 연동 테스트를 위해 고정 문자열을 저장한다.
    # STEP 00-3 실행 이후 update를 수행하면 기존 상세 링크가
    # 테스트 문자열로 덮어써지므로 이 단계에서만 테스트한다.
    # --------------------------------------------------------

    elif cmd == "update":

        # 전체 회원 중 이름이 "실습회원 A"인 회원만 추출한다.
        matches = [p for p in members(sid)
                   if name_of(p) == "실습회원 A"]

        # 회원이 정확히 한 명인지 확인한다.
        # 회원이 없거나 동명이인이 있다면 실행을 중단한다.
        if len(matches) != 1:
            raise RuntimeError("실습회원 A가 정확히 1명이어야 합니다.")

        # 회원 페이지의 고유 ID를 이용하여 추천 결과를 수정한다.
        update_member(matches[0]["id"], "API 연동 테스트 성공")

        print("추천 결과 갱신 성공")


# ============================================================
# 09. 프로그램 실행 진입점 (Entry Point)
# ============================================================
# 이 Python 파일을 직접 실행했을 때만 main()을 호출한다.
#
# 다른 Python 파일에서 import하는 경우에는
# main()이 자동으로 실행되지 않는다.
#
# 향후 FastAPI 또는 GPT 연동 프로그램에서
# 위의 함수들을 재사용하기 위한 구조이다.
# ============================================================

if __name__ == "__main__":
    main()
