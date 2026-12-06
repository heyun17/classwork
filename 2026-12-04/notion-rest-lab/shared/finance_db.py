import sqlite3
from contextlib import closing

from shared.paths import db_path


def connect_readonly():
    """조회 전용 연결: DB가 없을 때 새 빈 파일을 생성하지 않는다."""
    db = db_path()
    if not db.is_file():
        raise FileNotFoundError("먼저 python -m ai.save_db를 실행하세요.")
    return sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)

def search(kind="", keyword="", term=0, sort="max"):
    # 정렬 컬럼은 미리 정의된 값만 사용한다.
    order = "o.intr_rate" if sort == "base" else "o.intr_rate2"

    sql = f"""
        SELECT p.product_type, p.kor_co_nm, p.fin_prdt_nm,
               o.save_trm, o.intr_rate, o.intr_rate2
        FROM products p
        JOIN product_options o
          ON p.product_type = o.product_type
         AND p.fin_co_no = o.fin_co_no
         AND p.fin_prdt_cd = o.fin_prdt_cd
        WHERE 1 = 1
    """
    params = []

    if kind in ("예금", "적금"):
        sql += " AND p.product_type = ?"
        params.append(kind)
    if keyword:
        sql += " AND (p.kor_co_nm LIKE ? OR p.fin_prdt_nm LIKE ?)"
        params.extend([f"%{keyword}%"] * 2)
    if term > 0:
        sql += " AND o.save_trm = ?"
        params.append(term)

    sql += f" ORDER BY {order} IS NULL, {order} DESC LIMIT 100"

    with closing(connect_readonly()) as conn:
        conn.row_factory = sqlite3.Row
        # 상품 수와 옵션 목록을 하나의 읽기 스냅샷에서 조회한다.
        conn.execute("BEGIN")
        counts = dict(conn.execute("""
            SELECT product_type, COUNT(*) FROM products
            GROUP BY product_type
        """).fetchall())
        rows = [dict(r) for r in conn.execute(sql, params)]

    return {
        "deposit": counts.get("예금", 0),
        "saving": counts.get("적금", 0),
        "rows": rows
    }
