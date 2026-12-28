"""LangChain NL-to-SQL translator with deterministic offline fallback."""

import os
import re
from typing import Any

from dotenv import load_dotenv

load_dotenv()

try:
    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_groq import ChatGroq
    from langchain_openai import ChatOpenAI

    LANGCHAIN_AVAILABLE = True
except ImportError:  # pragma: no cover
    LANGCHAIN_AVAILABLE = False


def _clean_sql_output(raw: str) -> str:
    cleaned = raw.strip()
    fence = re.search(r"```(?:sql)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()
    return cleaned.rstrip(";")


def _llm_client() -> tuple[Any, str] | None:
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not LANGCHAIN_AVAILABLE:
        return None
    if groq_key:
        model = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b").strip()
        return ChatGroq(api_key=groq_key, model=model, temperature=0), "langchain-groq"
    if openai_key:
        return ChatOpenAI(api_key=openai_key, model="gpt-4o-mini", temperature=0), "langchain-openai"
    return None


def _rule_based_nl2sql(question: str) -> str:
    """Fallback SQL generator for common analytics questions."""
    q = question.lower()
    if "product" in q or "revenue" in q and "category" in q:
        return (
            "SELECT p.name AS product_name, p.category, SUM(oi.quantity) AS units_sold, "
            "ROUND(SUM(oi.subtotal), 2) AS total_revenue\n"
            "FROM order_items oi\n"
            "INNER JOIN products p ON p.id = oi.product_id\n"
            "INNER JOIN orders o ON o.id = oi.order_id\n"
            "WHERE o.status = 'completed'\n"
            "GROUP BY p.id, p.name, p.category\n"
            "ORDER BY total_revenue DESC"
        )
    if "customer" in q or "spend" in q or "top" in q:
        return (
            "SELECT c.name, c.tier, c.region, COUNT(o.id) AS order_count, "
            "ROUND(SUM(o.total_amount), 2) AS total_spent\n"
            "FROM customers c\n"
            "INNER JOIN orders o ON o.customer_id = c.id\n"
            "WHERE o.status = 'completed'\n"
            "GROUP BY c.id, c.name, c.tier, c.region\n"
            "ORDER BY total_spent DESC"
        )
    if "status" in q or "order" in q:
        return (
            "SELECT o.status, COUNT(*) AS order_count, ROUND(SUM(o.total_amount), 2) AS revenue\n"
            "FROM orders o\n"
            "GROUP BY o.status\n"
            "ORDER BY revenue DESC"
        )
    return (
        "SELECT o.id AS order_id, c.name AS customer_name, c.region, o.status, o.total_amount, o.ordered_at\n"
        "FROM orders o\n"
        "INNER JOIN customers c ON c.id = o.customer_id\n"
        "ORDER BY o.ordered_at DESC"
    )


def translate_nl_to_sql(question: str, schema_ddl: str) -> dict[str, str]:
    """Convert natural language question into SQL via LangChain or deterministic fallback."""
    client_pair = _llm_client()
    if client_pair is not None:
        llm, mode = client_pair
        prompt = (
            f"Database Schema (SQLite):\n{schema_ddl}\n\n"
            f"User Question: {question}\n\n"
            "Write ONE optimized, read-only SQLite SELECT query using explicit column names, "
            "indexed JOIN/WHERE columns, and no markdown commentary. Return SQL only."
        )
        res = llm.invoke(
            [
                SystemMessage(content="You are a senior database performance engineer. Output SQL only."),
                HumanMessage(content=prompt),
            ]
        )
        return {"sql": _clean_sql_output(str(res.content)), "mode": mode}

    return {"sql": _rule_based_nl2sql(question), "mode": "demo-offline"}
