import os
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx
from ai.settings import load_ai_env
from shared.paths import data_dir

load_ai_env()

# 예금과 적금의 공통 주소
BASE = "https://finlife.fss.or.kr/finlifeapi"

# 상품유형에 따라 호출할 API 주소를 선택한다.
URLS = {
    "예금": BASE + "/depositProductsSearch.json",
    "적금": BASE + "/savingProductsSearch.json"
}

def fetch_page(product_type, page=1):
    # 올바른 상품유형인지 확인
    if product_type not in URLS:
        raise ValueError("예금 또는 적금을 선택하세요.")

    key = os.getenv("FSS_API_KEY")
    if not key:
        raise RuntimeError("FSS_API_KEY를 설정하세요.")

    try:
        # 두 API의 공통 요청 변수는 그대로 사용한다.
        res = httpx.get(URLS[product_type], params={
            "auth": key,
            "topFinGrpNo": "020000",
            "pageNo": page
        }, timeout=30)

        print("HTTP 상태 코드:", res.status_code)
        if res.status_code != 200:
            raise RuntimeError("HTTP 요청 실패")

        result = res.json()["result"]
    except (httpx.HTTPError, ValueError, KeyError):
        # 인증키가 포함된 요청 URL은 출력하지 않는다.
        raise RuntimeError("API 연결 또는 응답 오류") from None

    # HTTP 200과 API 내부 성공 코드는 별도로 확인한다.
    if str(result.get("err_cd")) != "000":
        raise RuntimeError("API 조회 실패: 인증키와 요청 조건 확인")
    return result

if __name__ == "__main__":
    # 이번 단계에서는 사용자가 상품유형을 직접 선택한다.
    product_type = input("상품유형(예금/적금): ").strip()

    # 선택한 상품유형의 첫 페이지만 조회한다.
    result = fetch_page(product_type)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)

    # 적금은 기존 파일명을 유지하고 예금은 별도 파일로 저장
    filename = {
        "적금": "fss_sample.json",
        "예금": "fss_deposit.json"
    }[product_type]
    directory = data_dir()
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / filename
    # 성공한 응답만 같은 디렉터리의 임시 파일을 통해 교체한다.
    temp = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory,
                                prefix=filename + ".", suffix=".tmp", delete=False) as f:
            temp = Path(f.name)
            f.write(text)
        temp.replace(target)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    print(target, "저장 완료")
