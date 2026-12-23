# Prompt2SQL AI

**Live App:** https://prompt2sql-ai-yuvarajus-projects-e7a6bfc9.vercel.app

Prompt2SQL AI turns plain English questions into safe, optimized SQL queries, checks the database execution plan (`EXPLAIN QUERY PLAN`), and runs them against a sample analytics database so you can see both the SQL and the live results side by side.

---

## What It Does

1. **Plain English to SQL:** Ask questions like *"Show top customers by completed order revenue"* or *"Top products by revenue"* — translated via **LangChain** (`Groq` or `OpenAI`, with a built-in offline fallback when no API key is set).
2. **Automatic Query Optimization & Safety Checks:**
   - Blocks all write or destructive statements (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`) — strictly read-only `SELECT` / `WITH` queries only.
   - Automatically adds `LIMIT 50` to unbounded non-aggregated queries.
   - Flags common slow patterns such as `SELECT *`, leading-wildcard `LIKE '%...'`, and `IN (SELECT ...)`.
3. **Live `EXPLAIN QUERY PLAN` & Timing:** Shows whether the query used an index (`SEARCH`) or table scan along with execution time in milliseconds.
4. **Built-In Sample Database:** Comes pre-seeded with 4 indexed SQLite tables (`customers`, `products`, `orders`, `order_items`) so you can test it immediately.

---

## How It Works

```text
Plain English Prompt  --->  LangChain NL2SQL  --->  SQL Optimizer & Read-Only Guard
                                                               |
                                                               v
Results + Latency + Plan  <---  SQLite + EXPLAIN QUERY PLAN  <--+
```

---

## Tech Stack

- **Backend:** Python 3.12, FastAPI, Pydantic
- **AI Layer:** LangChain (`langchain-groq` / `langchain-openai`)
- **Database:** SQLite with pre-built B-Tree indexes (`EXPLAIN QUERY PLAN`)
- **Frontend:** HTML, Tailwind CSS

---

## Run It Locally

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8002
```

Then open `http://localhost:8002` in your browser.

### Environment Variables (`.env`)

- `GROQ_API_KEY` — Optional Groq API key for LangChain SQL generation
- `OPENAI_API_KEY` — Optional OpenAI API key *(used if `GROQ_API_KEY` is not set; if neither is set, built-in fallback rules handle common analytics queries)*

---

## Main API Endpoints

- `GET /api/health` — Check LLM configuration and loaded tables
- `GET /api/schema` — Inspect database tables and column types
- `POST /api/query` — Convert an English question into optimized SQL, execute it, and return results + query plan
- `POST /api/optimize` — Audit, optimize, and run a raw SQL `SELECT` query

---

## Run Tests

```bash
python -m unittest discover -s tests -v
```
