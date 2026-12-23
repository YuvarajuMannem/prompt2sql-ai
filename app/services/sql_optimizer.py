"""Read-only SQL safety validation and query optimization analyzer."""

import re
from typing import Any

FORBIDDEN_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|REPLACE|ATTACH|DETACH|PRAGMA)\b",
    re.IGNORECASE,
)


def validate_read_only_sql(sql: str) -> str:
    """Ensure SQL is a single read-only SELECT or WITH query."""
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        raise ValueError("Generated SQL query is empty.")
    if ";" in cleaned:
        raise ValueError("Multiple SQL statements are not permitted.")
    if not re.match(r"^(SELECT|WITH)\b", cleaned, re.IGNORECASE):
        raise ValueError("Only read-only SELECT or CTE (WITH) queries are allowed.")
    if FORBIDDEN_KEYWORDS.search(cleaned):
        raise ValueError("Mutating or DDL SQL keywords are blocked in read-only mode.")
    return cleaned


def optimize_sql_query(sql: str) -> dict[str, Any]:
    """Apply deterministic SQL optimizations and return optimization notes."""
    optimized = validate_read_only_sql(sql)
    optimizations: list[str] = []

    # 1. Replace unbounded SELECT * with explicit warning + LIMIT guard
    if re.search(r"\bSELECT\s+\*\s+FROM\b", optimized, re.IGNORECASE):
        optimizations.append("Avoid SELECT * in production; project only required columns to reduce I/O.")

    # 2. Enforce LIMIT on non-aggregated queries lacking LIMIT
    has_agg = bool(re.search(r"\b(COUNT|SUM|AVG|MIN|MAX|GROUP\s+BY)\b", optimized, re.IGNORECASE))
    if not has_agg and not re.search(r"\bLIMIT\s+\d+\b", optimized, re.IGNORECASE):
        optimized = f"{optimized}\nLIMIT 50"
        optimizations.append("Added LIMIT 50 to prevent unbounded result-set scans.")

    # 3. Detect non-sargable leading wildcard LIKE
    if re.search(r"LIKE\s+['\"]%[^'\"]+['\"]", optimized, re.IGNORECASE):
        optimizations.append("Leading wildcard LIKE '%...' disables B-Tree index lookup; consider FTS5 or prefix match.")

    # 4. Detect IN (SELECT ...) that can be rewritten as JOIN / EXISTS
    if re.search(r"\bIN\s*\(\s*SELECT\b", optimized, re.IGNORECASE):
        optimizations.append("Consider rewriting IN (SELECT ...) as an indexed INNER JOIN or EXISTS for faster execution.")

    if not optimizations:
        optimizations.append("Query already uses selective projection / indexed predicates cleanly.")

    return {
        "original_sql": sql.strip(),
        "optimized_sql": optimized,
        "optimizations": optimizations,
    }
