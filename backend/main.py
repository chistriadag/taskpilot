"""
FastAPI: API задач и раздача веб-дашборда.
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .db import get_pool, close_pool, list_tasks, get_task, create_task, mark_done, get_creator_by_code

API_KEY = os.getenv("API_KEY")
WEB_DIR = Path(__file__).resolve().parents[1] / "web"


def check_api_key(request: Request) -> None:
    if not API_KEY:
        return
    key = request.headers.get("X-API-Key") or request.query_params.get("api_key")
    if key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_pool()
    yield
    await close_pool()


app = FastAPI(title="TaskPilot API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Pydantic models ---

class TaskCreate(BaseModel):
    creator_id: int
    text: str
    deadline: str | None = None  # ISO datetime or date
    is_recurring: bool = False


class TaskResponse(BaseModel):
    id: int
    creator_id: int
    text: str
    deadline: str | None
    is_recurring: bool
    created_at: str | None


class AuthCodeRequest(BaseModel):
    code: str


# --- API routes ---

@app.post("/api/auth/code")
async def api_auth_code(request: Request, body: AuthCodeRequest):
    check_api_key(request)
    creator_id = await get_creator_by_code(body.code.strip())
    if creator_id is None:
        raise HTTPException(status_code=400, detail="Invalid or expired code")
    return {"creator_id": creator_id}


# --- Tasks API ---

@app.get("/api/tasks", response_model=list[TaskResponse])
async def api_list_tasks(request: Request, creator_id: int = Query(..., description="Telegram user ID")):
    check_api_key(request)
    items = await list_tasks(creator_id)
    return [TaskResponse(**t) for t in items]


@app.get("/api/tasks/{task_id}", response_model=TaskResponse)
async def api_get_task(request: Request, task_id: int, creator_id: int = Query(..., description="Telegram user ID")):
    check_api_key(request)
    task = await get_task(task_id, creator_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskResponse(**task)


@app.post("/api/tasks", response_model=dict)
async def api_create_task(request: Request, body: TaskCreate):
    check_api_key(request)
    deadline_dt = None
    if body.deadline:
        try:
            s = body.deadline.strip()
            if "T" in s or " " in s:
                deadline_dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
            else:
                deadline_dt = datetime.strptime(s[:10], "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid deadline format (use ISO or YYYY-MM-DD)")
    task_id = await create_task(
        creator_id=body.creator_id,
        text=body.text.strip(),
        deadline=deadline_dt,
        is_recurring=body.is_recurring,
    )
    return {"id": task_id, "ok": True}


@app.delete("/api/tasks/{task_id}")
async def api_delete_task(request: Request, task_id: int, creator_id: int = Query(..., description="Telegram user ID")):
    check_api_key(request)
    ok = await mark_done(task_id, creator_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Task not found or already done")
    return {"ok": True}


# --- Web dashboard ---

@app.get("/", response_class=HTMLResponse)
async def index():
    path = WEB_DIR / "index.html"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Dashboard not found")
    return path.read_text(encoding="utf-8")


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard():
    path = WEB_DIR / "index.html"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Dashboard not found")
    return path.read_text(encoding="utf-8")


if __name__ == "__main__":
    import uvicorn
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))
    uvicorn.run("backend.main:app", host=host, port=port, reload=True)
