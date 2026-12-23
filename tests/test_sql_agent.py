"""Tests for SQL Agent."""

import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app.db import AnalyticsDatabase
from app.main import app, db
from app.services.sql_optimizer import optimize_sql_query, validate_read_only_sql


class TestSQLAgent(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp_db.close()
        test_db = AnalyticsDatabase(self.tmp_db.name)
        db.db_path = test_db.db_path
        self.client = TestClient(app)

    def tearDown(self) -> None:
        if os.path.exists(self.tmp_db.name):
            os.remove(self.tmp_db.name)

    def test_read_only_guard_blocks_mutations(self) -> None:
        with self.assertRaises(ValueError):
            validate_read_only_sql("DROP TABLE customers;")
        with self.assertRaises(ValueError):
            validate_read_only_sql("SELECT * FROM orders; DELETE FROM orders;")

    def test_optimizer_adds_limit_and_flags_select_star(self) -> None:
        res = optimize_sql_query("SELECT * FROM orders")
        self.assertIn("LIMIT 50", res["optimized_sql"])
        self.assertTrue(any("SELECT *" in note for note in res["optimizations"]))

    def test_nl2sql_endpoint_executes_and_explains(self) -> None:
        resp = self.client.post("/api/query", json={"question": "Show top customers by spend"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertGreater(data["row_count"], 0)
        self.assertTrue(len(data["query_plan"]) > 0)


if __name__ == "__main__":
    unittest.main()
