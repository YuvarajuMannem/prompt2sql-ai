"""SQLite sample e-commerce database, indexing, and schema introspection."""

from contextlib import closing, contextmanager
import os
import sqlite3
import time
from typing import Any, Iterator


class AnalyticsDatabase:
    def __init__(self, db_path: str | None = None) -> None:
        default_path = "/tmp/analytics.db" if os.getenv("VERCEL") else "analytics.db"
        self.db_path = db_path or os.getenv("DATABASE_PATH", default_path)
        self._init_and_seed()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            with conn:
                yield conn

    def _init_and_seed(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS customers (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    tier TEXT NOT NULL,
                    region TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    unit_price REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY,
                    customer_id INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    total_amount REAL NOT NULL,
                    ordered_at TEXT NOT NULL,
                    FOREIGN KEY (customer_id) REFERENCES customers(id)
                );
                CREATE TABLE IF NOT EXISTS order_items (
                    id INTEGER PRIMARY KEY,
                    order_id INTEGER NOT NULL,
                    product_id INTEGER NOT NULL,
                    quantity INTEGER NOT NULL,
                    subtotal REAL NOT NULL,
                    FOREIGN KEY (order_id) REFERENCES orders(id),
                    FOREIGN KEY (product_id) REFERENCES products(id)
                );
                CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
                CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
                CREATE INDEX IF NOT EXISTS idx_orders_date ON orders(ordered_at);
                CREATE INDEX IF NOT EXISTS idx_items_order ON order_items(order_id);
                CREATE INDEX IF NOT EXISTS idx_items_product ON order_items(product_id);
                """
            )
            count = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
            if count == 0:
                self._seed_data(conn)

    def _seed_data(self, conn: sqlite3.Connection) -> None:
        customers = [
            (1, "Aarav Sharma", "aarav@example.com", "Enterprise", "APAC", "2025-01-12"),
            (2, "Maya Patel", "maya@example.com", "Pro", "NA", "2025-02-04"),
            (3, "Liam Chen", "liam@example.com", "Enterprise", "APAC", "2025-02-19"),
            (4, "Sofia Gomez", "sofia@example.com", "Starter", "EU", "2025-03-08"),
            (5, "Noah Brooks", "noah@example.com", "Pro", "NA", "2025-04-15"),
            (6, "Diya Nair", "diya@example.com", "Enterprise", "APAC", "2025-05-22"),
        ]
        products = [
            (1, "VectorDB Cloud Pro", "Infrastructure", 299.0),
            (2, "LLM Gateway Enterprise", "AI Platform", 599.0),
            (3, "Observability Suite", "DevTools", 149.0),
            (4, "SQL Optimizer Add-on", "Analytics", 199.0),
        ]
        orders = [
            (101, 1, "completed", 898.0, "2025-06-01"),
            (102, 2, "completed", 299.0, "2025-06-03"),
            (103, 3, "completed", 1198.0, "2025-06-07"),
            (104, 4, "pending", 149.0, "2025-06-10"),
            (105, 1, "completed", 599.0, "2025-06-14"),
            (106, 5, "cancelled", 199.0, "2025-06-16"),
            (107, 6, "completed", 997.0, "2025-06-18"),
            (108, 3, "completed", 498.0, "2025-06-21"),
        ]
        order_items = [
            (1, 101, 1, 1, 299.0),
            (2, 101, 2, 1, 599.0),
            (3, 102, 1, 1, 299.0),
            (4, 103, 2, 2, 1198.0),
            (5, 104, 3, 1, 149.0),
            (6, 105, 2, 1, 599.0),
            (7, 106, 4, 1, 199.0),
            (8, 107, 2, 1, 599.0),
            (9, 107, 4, 2, 398.0),
            (10, 108, 1, 1, 299.0),
            (11, 108, 4, 1, 199.0),
        ]
        conn.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?)", customers)
        conn.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", products)
        conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", orders)
        conn.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?)", order_items)

    def get_schema(self) -> dict[str, list[dict[str, str]]]:
        schema: dict[str, list[dict[str, str]]] = {}
        with self.connect() as conn:
            tables = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            for row in tables:
                table_name = row["name"]
                cols = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
                schema[table_name] = [
                    {"name": c["name"], "type": c["type"]} for c in cols
                ]
        return schema

    def schema_ddl_text(self) -> str:
        schema = self.get_schema()
        lines = []
        for table, cols in schema.items():
            col_desc = ", ".join(f"{c['name']} {c['type']}" for c in cols)
            lines.append(f"TABLE {table} ({col_desc})")
        return "\n".join(lines)

    def execute_read_only(self, sql: str) -> dict[str, Any]:
        with self.connect() as conn:
            plan_rows = conn.execute(f"EXPLAIN QUERY PLAN {sql}").fetchall()
            plan = [dict(r) for r in plan_rows]

            start = time.perf_counter()
            rows = conn.execute(sql).fetchall()
            elapsed_ms = round((time.perf_counter() - start) * 1000, 3)

        columns = list(rows[0].keys()) if rows else []
        data = [dict(r) for r in rows]
        return {
            "columns": columns,
            "rows": data,
            "row_count": len(data),
            "execution_ms": elapsed_ms,
            "query_plan": plan,
        }
