"""
Слой работы с PostgreSQL для API (та же схема, что у бота).
"""
from __future__ import annotations

import os
import asyncio
from pathlib import Path
from datetime import datetime

import asyncpg
from dotenv import load_dotenv

_root = Path(__file__).resolve().parents[1]
_env_path = _root / ".env"
if not _env_path.exists():
    _env_path = _root / "taskpilot" / ".env"
load_dotenv(dotenv_path=_env_path, override=True)

DATABASE_URL = os.getenv("DATABASE_URL")

_pool: asyncpg.Pool | None = None
_pool_lock = asyncio.Lock()


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        async with _pool_lock:
            if _pool is None:
                if not DATABASE_URL:
                    raise RuntimeError("DATABASE_URL не найден в .env")
                _pool = await asyncpg.create_pool(
                    dsn=DATABASE_URL,
                    min_size=1,
                    max_size=10,
                    command_timeout=30,
                )
    return _pool


async def close_pool() -> None:
    global _pool
    async with _pool_lock:
        if _pool is not None:
            await _pool.close()
            _pool = None


def _row_to_task(r: dict) -> dict:
    deadline = r.get("deadline")
    return {
        "id": r["id"],
        "creator_id": r["creator_id"],
        "text": r["text"],
        "deadline": deadline.isoformat() if deadline else None,
        "is_recurring": r.get("is_recurring", False),
        "created_at": r["created_at"].isoformat() if r.get("created_at") else None,
    }


async def list_tasks(creator_id: int, limit: int = 50) -> list[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, creator_id, text, deadline, is_recurring, created_at
            FROM tasks
            WHERE creator_id = $1
            ORDER BY
                CASE WHEN deadline IS NULL THEN 1 ELSE 0 END,
                deadline ASC,
                id DESC
            LIMIT $2
            """,
            creator_id,
            limit,
        )
        return [_row_to_task(dict(r)) for r in rows]


async def get_task(task_id: int, creator_id: int | None = None) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        if creator_id is None:
            row = await conn.fetchrow(
                "SELECT id, creator_id, text, deadline, is_recurring, created_at FROM tasks WHERE id = $1",
                task_id,
            )
        else:
            row = await conn.fetchrow(
                "SELECT id, creator_id, text, deadline, is_recurring, created_at FROM tasks WHERE id = $1 AND creator_id = $2",
                task_id,
                creator_id,
            )
        return _row_to_task(dict(row)) if row else None


async def create_task(
    creator_id: int,
    text: str,
    deadline: datetime | None,
    is_recurring: bool,
) -> int:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO tasks (creator_id, text, deadline, is_recurring)
            VALUES ($1, $2, $3, $4)
            RETURNING id
            """,
            creator_id,
            text,
            deadline,
            is_recurring,
        )
        return int(row["id"])


async def mark_done(task_id: int, creator_id: int | None = None) -> bool:
    pool = await get_pool()
    async with pool.acquire() as conn:
        if creator_id is None:
            res = await conn.execute("DELETE FROM tasks WHERE id = $1", task_id)
        else:
            res = await conn.execute(
                "DELETE FROM tasks WHERE id = $1 AND creator_id = $2",
                task_id,
                creator_id,
            )
        return res.strip().endswith("1")


async def get_creator_by_code(code: str) -> int | None:
    """Проверяет код входа, возвращает creator_id или None. Код после использования удаляется."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT creator_id FROM link_codes WHERE code = $1 AND expires_at > NOW()",
            code.strip(),
        )
        if not row:
            return None
        creator_id = int(row["creator_id"])
        await conn.execute("DELETE FROM link_codes WHERE code = $1", code.strip())
        return creator_id
