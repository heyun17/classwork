"""Offline tests: synthetic DB, mocked external APIs, no real account access."""
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import types
import unittest
from contextlib import closing
from unittest.mock import Mock, patch

import httpx
from fastapi.testclient import TestClient

# A missing SDK can be simulated ONLY in this test process. Production requires
# ai/requirements.txt. No real provider is contacted even when the SDK exists.
HAS_OPENAI = importlib.util.find_spec("openai") is not None
if not HAS_OPENAI:
    print("TEST NOTICE: OpenAI SDK unavailable; test-only stub in use.")
    sdk = types.ModuleType("openai")
    sdk.OpenAIError = type("OpenAIError", (Exception,), {})
    sdk.OpenAI = Mock(side_effect=AssertionError("Unmocked OpenAI call"))
    sys.modules["openai"] = sdk

# Tests never load actual ai/.env credentials.
with patch("dotenv.load_dotenv"):
    from ai import ai_chat, app as ai_app, fss_api, notion_lab, recommend, save_db
from shared.finance_db import connect_readonly, search
from shared.paths import db_path
from web import app as web_app


REQUEST = {"message": "금리가 높은 상품을 설명해 줘.", "kind": "예금",
           "keyword": "", "term": 12, "sort": "max"}
ANSWER = "테스트용 모의 답변"


def sample(kind):
    code = "D" if kind == "예금" else "S"
    return {"err_cd": "000", "baseList": [
        {"fin_co_no": "001", "fin_prdt_cd": code, "kor_co_nm": "테스트은행",
         "fin_prdt_nm": "테스트" + kind, "join_member": "개인", "spcl_cnd": "없음"}
    ], "optionList": [
        {"fin_co_no": "001", "fin_prdt_cd": code, "save_trm": "12",
         "intr_rate_type": "S", "intr_rate": 2.0, "intr_rate2": 4.0,
         **({"rsrv_type": "F"} if kind == "적금" else {})},
        {"fin_co_no": "001", "fin_prdt_cd": code, "save_trm": "6",
         "intr_rate_type": "S", "intr_rate": 3.0, "intr_rate2": 3.5,
         **({"rsrv_type": "F"} if kind == "적금" else {})}
    ]}


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="finance-test-")
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "finance.db"
        env = patch.dict(os.environ, {"DB_PATH": str(self.path),
            "AI_SERVER_URL": "http://127.0.0.1:8001", "OPENAI_API_KEY": "test-not-real",
            "OPENAI_MODEL": "test-model", "FSS_API_KEY": "test-not-real",
            "NOTION_TOKEN": "test-not-real", "NOTION_MEMBER_DB_ID": "test-db"})
        env.start()
        self.addCleanup(env.stop)
        self.sources = {k: sample(k) for k in ("예금", "적금")}
        for kind, name in save_db.FILES.items():
            (self.path.parent / name).write_text(json.dumps(self.sources[kind]), encoding="utf-8")
        with closing(sqlite3.connect(self.path)) as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            with conn:
                save_db.create_tables(conn)
                save_db.save(conn, self.sources)
        self.web = TestClient(web_app.app)
        self.ai = TestClient(ai_app.app)
        self.addCleanup(self.web.close)
        self.addCleanup(self.ai.close)
        # Prevent accidentally calling real providers in every test.
        for target in ("ai.ai_chat.OpenAI", "ai.recommend.OpenAI", "httpx.get", "httpx.request", "httpx.post"):
            guard = patch(target, side_effect=AssertionError("Unexpected external call"))
            guard.start()
            self.addCleanup(guard.stop)

    def sdk_answer(self):
        return Mock(responses=Mock(create=Mock(return_value=types.SimpleNamespace(
            status="completed", output_text=ANSWER))))

    def relay(self, url, *, json, timeout, trust_env):
        self.assertEqual(url, "http://127.0.0.1:8001/api/chat")
        self.assertEqual(timeout, 60)
        self.assertFalse(trust_env)
        return self.ai.post("/api/chat", json=json)

    def test_web_search_and_html(self):
        response = self.web.get("/api/products", params={"kind":"예금", "term":12})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual((data["deposit"], data["saving"], len(data["rows"])), (1,1,1))
        self.assertEqual(data["rows"][0]["save_trm"], 12)
        self.assertEqual(self.web.get("/").status_code, 200)
        self.assertIn("금융상품 검색 대시보드", self.web.get("/").text)
        self.assertEqual(search("적금", "테스트은행", sort="base")["rows"][0]["save_trm"], 6)
        self.assertEqual(search("적금", sort="max")["rows"][0]["save_trm"], 12)

    def test_web_independent_import(self):
        # Check in a clean process, not after AI was imported by the test runner.
        code = """import sys
from web.app import app
assert not any(n == 'openai' or n.startswith('ai.') or n == 'dotenv' for n in sys.modules)
"""
        subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).resolve().parents[1])

    def test_direct_ai_and_relay(self):
        sdk = self.sdk_answer()
        with patch("ai.ai_chat.OpenAI", return_value=sdk), patch("web.app.httpx.post", side_effect=self.relay) as call:
            direct = self.ai.post("/api/chat", json=REQUEST)
            self.assertEqual(direct.json(), {"answer":ANSWER})
            response = self.web.post("/api/chat", json=REQUEST)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), direct.json())
            self.assertEqual(call.call_count, 1)
            payload = json.loads(sdk.responses.create.call_args.kwargs["input"])
            self.assertEqual(payload["context"]["provided_options"], 1)
            self.assertEqual(payload["context"]["rows"][0]["save_trm"], 12)
            self.assertEqual(payload["question"], REQUEST["message"])

    def test_ai_outage_and_recovery(self):
        with patch("web.app.httpx.post", side_effect=httpx.ConnectError("offline")) as call:
            self.assertEqual(self.web.post("/api/chat", json=REQUEST).status_code, 502)
            self.assertEqual(call.call_count, 1)
            self.assertEqual(self.web.get("/health").json(), {"status":"ok"})
            self.assertEqual(self.web.get("/api/products").status_code, 200)
            self.assertEqual(self.web.get("/").status_code, 200)
        with patch("ai.ai_chat.OpenAI", return_value=self.sdk_answer()), patch("web.app.httpx.post", side_effect=self.relay):
            self.assertEqual(self.web.post("/api/chat", json=REQUEST).json(), {"answer":ANSWER})

    def test_relay_timeout(self):
        with patch("web.app.httpx.post", side_effect=httpx.ReadTimeout("secret")) as call:
            response = self.web.post("/api/chat", json=REQUEST)
            self.assertEqual(response.status_code, 504)
            self.assertNotIn("secret", response.text)
            self.assertEqual(call.call_count, 1)

    def test_invalid_upstream_response(self):
        for response in (httpx.Response(200, text="not json"), httpx.Response(200, json={}),
                         httpx.Response(200, json={"answer":"  "}), httpx.Response(500, text="secret")):
            with self.subTest(response=response), patch("web.app.httpx.post", return_value=response):
                result = self.web.post("/api/chat", json=REQUEST)
                self.assertEqual(result.status_code, 502)
                self.assertNotIn("secret", result.text)

    def test_input_validation(self):
        for client in (self.web, self.ai):
            self.assertEqual(client.post("/api/chat", json={"message":"   "}).status_code, 400)
            self.assertEqual(client.post("/api/chat", json={"message":""}).status_code, 422)
            self.assertEqual(client.post("/api/chat", json={**REQUEST, "term":-1}).status_code, 422)

    def test_missing_key_isolated(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY":"", "NOTION_TOKEN":""}), patch("web.app.httpx.post", side_effect=self.relay):
            self.assertEqual(self.ai.get("/health").status_code, 200)
            self.assertEqual(self.ai.post("/api/chat", json=REQUEST).status_code, 503)
            self.assertEqual(self.web.post("/api/chat", json=REQUEST).status_code, 503)
            self.assertEqual(self.web.get("/api/products").status_code, 200)
            with self.assertRaises(RuntimeError):
                notion_lab.request_headers()
        # Notion token is not needed for the chatbot.
        with patch.dict(os.environ, {"NOTION_TOKEN":""}), patch("ai.ai_chat.OpenAI", return_value=self.sdk_answer()):
            self.assertEqual(self.ai.post("/api/chat", json=REQUEST).status_code, 200)

    def test_provider_error_not_exposed(self):
        from openai import OpenAIError
        with patch("ai.ai_chat.OpenAI", side_effect=OpenAIError("secret")):
            response = self.ai.post("/api/chat", json=REQUEST)
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("secret", response.text)

    def test_missing_db_no_empty_file(self):
        missing = self.path.parent / "missing.db"
        with patch.dict(os.environ, {"DB_PATH":str(missing)}):
            self.assertEqual(self.web.get("/api/products").status_code, 503)
            self.assertEqual(self.ai.post("/api/chat", json=REQUEST).status_code, 503)
            self.assertFalse(missing.exists())
            self.assertEqual(self.web.get("/health").status_code, 200)

    def test_readonly_database(self):
        self.assertEqual(db_path(), self.path)
        with closing(connect_readonly()) as conn:
            with self.assertRaises(sqlite3.OperationalError):
                conn.execute("DELETE FROM products")
        self.assertEqual(search()["deposit"], 1)

    def test_repeated_load_and_rollback(self):
        save_db.main()
        save_db.main()
        before = search()
        bad = sample("예금")
        bad["baseList"].append(dict(bad["baseList"][0]))
        (self.path.parent / "fss_deposit.json").write_text(json.dumps(bad), encoding="utf-8")
        with self.assertRaises(sqlite3.IntegrityError):
            save_db.main()
        self.assertEqual(search(), before)

    def test_bad_source_does_not_replace_db(self):
        before = search()
        (self.path.parent / "fss_sample.json").write_text('{"err_cd":"999"}', encoding="utf-8")
        with self.assertRaises(RuntimeError):
            save_db.main()
        self.assertEqual(search(), before)

    def test_fss_contract(self):
        with patch("ai.fss_api.httpx.get", return_value=httpx.Response(200,json={"result":sample("예금")})) as get:
            self.assertEqual(fss_api.fetch_page("예금"), sample("예금"))
            self.assertEqual(get.call_args.kwargs["params"]["pageNo"], 1)
            self.assertEqual(get.call_args.kwargs["params"]["topFinGrpNo"], "020000")
        with patch("ai.fss_api.httpx.get", return_value=httpx.Response(200,json={"result":{"err_cd":"999"}})):
            with self.assertRaises(RuntimeError):
                fss_api.fetch_page("예금")

    def test_notion_and_recommend_contract(self):
        self.assertEqual(notion_lab.request_headers()["Notion-Version"], "2026-03-11")
        rows = recommend.search_products("적금")
        self.assertEqual(len(rows), 2)
        sdk = self.sdk_answer()
        self.assertEqual(recommend.recommend(sdk, 30, "적금", "12개월", rows), ANSWER)
        payload = json.loads(sdk.responses.create.call_args.kwargs["input"])
        self.assertEqual(set(payload), {"age", "product_type", "preference", "products"})
        with patch("ai.recommend.call", return_value={"url":"https://example.invalid/detail"}) as call:
            url = recommend.create_detail("fake-page", "가상회원", "적금", "12개월", ANSWER)
            recommend.save_link("fake-page", url)
            self.assertEqual(call.call_count, 2)
            self.assertEqual(call.call_args.args[:2], ("PATCH", "/pages/fake-page"))
            self.assertIn("추천결과", call.call_args.kwargs["json"]["properties"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
