import json
import sqlite3
from contextlib import closing

from ai.settings import load_ai_env
from shared.paths import data_dir, db_path

load_ai_env()

FILES = {
    "적금": "fss_sample.json",
    "예금": "fss_deposit.json"
}

def load_json():
    # 두 파일을 먼저 읽고 정상 응답인지 확인한다.
    sources = {}
    for product_type, filename in FILES.items():
        data = json.loads((data_dir() / filename).read_text(encoding="utf-8"))
        if str(data.get("err_cd")) != "000":
            raise RuntimeError(f"{filename}: API 오류")
        if not data["baseList"] or not data["optionList"]:
            raise RuntimeError(f"{filename}: 데이터 없음")
        sources[product_type] = data
    return sources

def create_tables(conn):
    # 상품 기본 정보
    conn.execute("""
        CREATE TABLE IF NOT EXISTS products (
            product_type TEXT NOT NULL,
            fin_co_no TEXT NOT NULL,
            fin_prdt_cd TEXT NOT NULL,
            kor_co_nm TEXT,
            fin_prdt_nm TEXT,
            join_member TEXT,
            spcl_cnd TEXT,
            PRIMARY KEY (product_type, fin_co_no, fin_prdt_cd)
        )
    """)

    # 한 상품에 여러 기간 및 금리 옵션이 존재할 수 있다.
    conn.execute("""
        CREATE TABLE IF NOT EXISTS product_options (
            product_type TEXT NOT NULL,
            fin_co_no TEXT NOT NULL,
            fin_prdt_cd TEXT NOT NULL,
            save_trm INTEGER NOT NULL,
            intr_rate_type TEXT NOT NULL,
            rsrv_type TEXT NOT NULL,
            intr_rate REAL,
            intr_rate2 REAL,
            PRIMARY KEY (product_type, fin_co_no, fin_prdt_cd,
                         save_trm, intr_rate_type, rsrv_type),
            FOREIGN KEY (product_type, fin_co_no, fin_prdt_cd)
                REFERENCES products
                (product_type, fin_co_no, fin_prdt_cd)
        )
    """)

def save(conn, sources):
    # 이 실습 전용 DB의 기존 데이터를 새 스냅샷으로 교체한다.
    # 외래 키 관계 때문에 옵션을 먼저 삭제한다.
    conn.execute("DELETE FROM product_options")
    conn.execute("DELETE FROM products")

    for kind, data in sources.items():
        # 상품 기본 정보부터 INSERT
        conn.executemany("""
            INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?)
        """, [
            (kind, p["fin_co_no"], p["fin_prdt_cd"],
             p.get("kor_co_nm"), p.get("fin_prdt_nm"),
             p.get("join_member"), p.get("spcl_cnd"))
            for p in data["baseList"]
        ])

        # 이어서 상품별 금리 정보 INSERT
        conn.executemany("""
            INSERT INTO product_options VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            (kind, o["fin_co_no"], o["fin_prdt_cd"],
             int(o["save_trm"]), o["intr_rate_type"],
             o.get("rsrv_type") or "",
             o.get("intr_rate"), o.get("intr_rate2"))
            for o in data["optionList"]
        ])

def main():
    sources = load_json()
    db = db_path()
    db.parent.mkdir(parents=True, exist_ok=True)
    # 파일이 없다면 SQLite가 finance.db를 생성한다.
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        # 저장 실패 시 기존 데이터가 유지되도록 트랜잭션 사용
        with conn:
            conn.execute("BEGIN")
            create_tables(conn)
            save(conn, sources)
        for table in ("products", "product_options"):
            rows = conn.execute(
                f"SELECT product_type, COUNT(*) FROM {table} "
                "GROUP BY product_type"
            ).fetchall()
            print(table, rows)
    print("저장 완료:", db)

if __name__ == "__main__":
    main()
