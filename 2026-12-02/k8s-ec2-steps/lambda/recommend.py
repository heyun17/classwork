import json
import random
from datetime import datetime, timezone, timedelta

PRODUCTS = ["무선 이어폰", "캠핑 의자", "전기 주전자", "러닝화", "텔블러", "보조 배터리"]


def handler(event, context):
    """ALB가 /lambda 요청을 보내면 오늘의 추천 상품을 JSON으로 돌려준다."""
    kst = datetime.now(timezone(timedelta(hours=9)))
    body = {
        "source": "lambda",
        "recommend": random.choice(PRODUCTS),
        "time": kst.strftime("%Y-%m-%d %H:%M:%S"),
        "request_id": context.aws_request_id,
    }
    # ALB 대상인 Lambda는 이 형식으로 응답해야 한다
    return {
        "statusCode": 200,
        "statusDescription": "200 OK",
        "isBase64Encoded": False,
        "headers": {"Content-Type": "application/json; charset=utf-8"},
        "body": json.dumps(body, ensure_ascii=False),
    }
