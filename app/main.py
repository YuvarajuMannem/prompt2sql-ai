"""FastAPI entrypoint for SQL Agent."""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.db import AnalyticsDatabase
from app.services.nl2sql_agent import translate_nl_to_sql
from app.services.sql_optimizer import optimize_sql_query

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(title="Prompt2SQL AI", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

db = AnalyticsDatabase()

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3)


class RawSqlRequest(BaseModel):
    sql: str = Field(..., min_length=6)


@app.get("/", include_in_schema=False)
async def serve_ui() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/health")
async def health() -> dict[str, object]:
    return {
        "status": "ok",
        "llm_configured": bool(os.getenv("GROQ_API_KEY", "").strip() or os.getenv("OPENAI_API_KEY", "").strip()),
        "tables": list(db.get_schema().keys()),
    }


@app.get("/api/schema")
async def get_schema() -> dict[str, object]:
    return {"schema": db.get_schema()}


@app.post("/api/query")
async def natural_language_query(req: QueryRequest) -> dict[str, object]:
    try:
        translated = translate_nl_to_sql(req.question, db.schema_ddl_text())
        opt = optimize_sql_query(translated["sql"])
        exec_result = db.execute_read_only(opt["optimized_sql"])
        return {
            "question": req.question,
            "mode": translated["mode"],
            **opt,
            **exec_result,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Query execution error: {exc}") from exc


@app.post("/api/optimize")
async def optimize_and_run_sql(req: RawSqlRequest) -> dict[str, object]:
    try:
        opt = optimize_sql_query(req.sql)
        exec_result = db.execute_read_only(opt["optimized_sql"])
        return {**opt, **exec_result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"SQL error: {exc}") from exc
