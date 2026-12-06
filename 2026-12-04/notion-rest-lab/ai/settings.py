"""AI 서비스의 인증정보만 로딩한다. Web은 이 모듈을 사용하지 않는다."""
from pathlib import Path
from dotenv import load_dotenv


def load_ai_env():
    # 프로세스에 이미 설정된 환경변수를 우선한다.
    load_dotenv(Path(__file__).resolve().parent / ".env", override=False)
