"""공통 데이터 경로. 현재 작업 디렉터리와 무관한 기본값을 사용한다."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def db_path() -> Path:
    value = os.getenv("DB_PATH")
    if not value:
        return ROOT / "data" / "finance.db"
    path = Path(value).expanduser()
    return (path if path.is_absolute() else ROOT / path).resolve()


def data_dir() -> Path:
    # DB와 원천 JSON은 동일한 데이터 디렉터리에서 관리한다.
    return db_path().parent
