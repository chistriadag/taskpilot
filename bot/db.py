import os
import asyncio
from pathlib import Path
from datetime import datetime, timedelta

import asyncpg
from asyncpg.exceptions import ConnectionDoesNotExistError, InterfaceError
from dotenv import load_dotenv

_root = Path(__file__).resolve().parents[1]
_env_path = _root / ".env"
if not _env_path.exists():
    _env_path = _root / "taskpilot" / ".env"
load_dotenv(dotenv_path=_env_path, override=True)

DATABASE_URL = os.getenv("DATABASE_URL")

_pool: asyncpg.Pool | None = None
_pool_lock = asyncio.Lock()  # защита от гонок (параллельные апдейты)


# =========================
# Pool lifecycle (stable)
# =========================

async def _create_pool() -> asyncpg.Pool:
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL не найден в .env")

    return await asyncpg.create_pool(
        dsn=DATABASE_URL,
        min_size=1,
        max_size=10,
        command_timeout=30,
        max_inactive_connection_lifetime=60,
        server_settings={
            "tcp_keepalives_idle": "30",
            "tcp_keepalives_interval": "10",
            "tcp_keepalives_count": "3",
        },
    )


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        async with _pool_lock:
            if _pool is None:
                _pool = await _create_pool()
    return _pool


async def _reset_pool() -> asyncpg.Pool:
    """
    Жёстко сбрасываем пул и создаём новый.
    Важно для Windows: close() иногда падает/зависает при WinError 121.
    Мы НЕ даём этому уронить бота.
    """
    global _pool
    async with _pool_lock:
        old = _pool
        _pool = None

        if old is not None:
            try:
                await asyncio.wait_for(old.close(), timeout=5)
            except Exception:
                pass

        _pool = await _create_pool()
        return _pool


async def _with_retry(fn, attempts: int = 2):
    """
    fn должен принимать pool: fn(pool) -> awaitable
    При ошибках соединения/пула: сброс пула + повтор.
    Повтор всегда идёт с НОВЫМ pool.
    """
    last_exc: Exception | None = None

    for _ in range(attempts):
        try:
            pool = await get_pool()
            return await fn(pool)
        except (ConnectionDoesNotExistError, InterfaceError, OSError) as e:
            last_exc = e
            await _reset_pool()

    raise last_exc  # type: ignore[misc]


# =========================
# Helpers
# =========================

def _parse_deadline_from_draft(draft: dict) -> datetime | None:
    deadline_dt = draft.get("deadline_dt")
    if isinstance(deadline_dt, datetime):
        return deadline_dt

    deadline_str = (draft.get("deadline") or "").strip()
    if deadline_str:
        return datetime.strptime(deadline_str, "%d.%m.%Y %H:%M")

    return None


def _to_time_hm(deadline: datetime | None) -> str | None:
    return deadline.strftime("%H:%M") if isinstance(deadline, datetime) else None


def _normalize_row_for_handlers(row: dict) -> dict:
    """
    Подгоняем под хендлеры my_tasks/today:
    - task_type: one_time/recurring
    - deadline_dt: datetime|None
    - time_hm: HH:MM|None
    - status: open (пока нет статусов)
    """
    r = dict(row)
    is_recurring = bool(r.get("is_recurring"))
    r["task_type"] = "recurring" if is_recurring else "one_time"
    r["deadline_dt"] = r.get("deadline")  # datetime|None
    r["time_hm"] = r.get("time_hm") or _to_time_hm(r["deadline_dt"])
    r["status"] = r.get("status") or "open"
    return r


# =========================
# CRUD
# =========================

async def create_task(
    creator_id: int,
    text: str,
    deadline: datetime | None,
    is_recurring: bool,
) -> int:
    async def run(pool: asyncpg.Pool):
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

    return await _with_retry(run)


async def insert_task_from_draft(user_id: int, draft: dict) -> int:
    """
    draft ожидается с ключами:
      - text
      - task_type: one_time | recurring
      - deadline_dt (datetime) или deadline (строка "DD.MM.YYYY HH:MM") — для one_time
      - time_hm (опционально) — для recurring
    """
    text = (draft.get("text") or "").strip()
    if not text:
        raise ValueError("Пустой текст задачи")

    task_type = (draft.get("task_type") or "one_time").strip().lower()
    is_recurring = (task_type == "recurring")

    deadline_dt = _parse_deadline_from_draft(draft)

    # дедлайн обязателен только для разовой
    if not is_recurring and deadline_dt is None:
        raise ValueError("Не найден дедлайн в draft (нет deadline_dt и deadline)")

    return await create_task(
        creator_id=user_id,
        text=text,
        deadline=deadline_dt,  # None допустим для recurring
        is_recurring=is_recurring,
    )


async def list_tasks(creator_id: int, limit: int = 50) -> list[dict]:
    async def run(pool: asyncpg.Pool):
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
            return [_normalize_row_for_handlers(dict(r)) for r in rows]

    return await _with_retry(run)


async def get_task(task_id: int, creator_id: int | None = None) -> dict | None:
    async def run(pool: asyncpg.Pool):
        async with pool.acquire() as conn:
            if creator_id is None:
                row = await conn.fetchrow(
                    """
                    SELECT id, creator_id, text, deadline, is_recurring, created_at
                    FROM tasks
                    WHERE id = $1
                    """,
                    task_id,
                )
            else:
                row = await conn.fetchrow(
                    """
                    SELECT id, creator_id, text, deadline, is_recurring, created_at
                    FROM tasks
                    WHERE id = $1 AND creator_id = $2
                    """,
                    task_id,
                    creator_id,
                )
            return _normalize_row_for_handlers(dict(row)) if row else None

    return await _with_retry(run)


async def mark_done(task_id: int, creator_id: int | None = None) -> bool:
    async def run(pool: asyncpg.Pool):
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

    return await _with_retry(run)


# =========================
# Коды входа на веб-дашборд
# =========================

async def create_link_code(creator_id: int, ttl_minutes: int = 10) -> str:
    """Генерирует 6-значный код для входа на дашборд. Возвращает код."""
    import secrets
    code = "".join(secrets.choice("0123456789") for _ in range(6))
    expires = datetime.now() + timedelta(minutes=ttl_minutes)

    async def run(pool: asyncpg.Pool):
        async with pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO link_codes (code, creator_id, expires_at) VALUES ($1, $2, $3)",
                code,
                creator_id,
                expires,
            )
        return code

    return await _with_retry(run)


# =========================
# Recurring/today helpers + stubs
# =========================

async def list_recurring_tasks(creator_id: int, limit: int = 200) -> list[dict]:
    async def run(pool: asyncpg.Pool):
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, creator_id, text, deadline, is_recurring, created_at
                FROM tasks
                WHERE creator_id = $1 AND is_recurring = true
                ORDER BY id DESC
                LIMIT $2
                """,
                creator_id,
                limit,
            )
            return [_normalize_row_for_handlers(dict(r)) for r in rows]

    return await _with_retry(run)


async def list_one_time_open_for_date(creator_id: int, date_iso: str, limit: int = 200) -> list[dict]:
    async def run(pool: asyncpg.Pool):
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, creator_id, text, deadline, is_recurring, created_at
                FROM tasks
                WHERE creator_id = $1
                  AND is_recurring = false
                  AND deadline >= ($2::date)
                  AND deadline <  ($2::date + INTERVAL '1 day')
                ORDER BY deadline ASC, id DESC
                LIMIT $3
                """,
                creator_id,
                date_iso,
                limit,
            )
            return [_normalize_row_for_handlers(dict(r)) for r in rows]

    return await _with_retry(run)


async def list_today_tasks(creator_id: int, date_iso: str, limit: int = 200) -> list[dict]:
    """Разовые задачи на дату (регулярные через инстансы — позже)."""
    return await list_one_time_open_for_date(creator_id, date_iso, limit=limit)


# Заглушки под будущие "инстансы" регулярных задач
async def upsert_instance(*args, **kwargs):
    return None


async def list_instances_for_date(creator_id: int, date_iso: str):
    return []


async def get_instance(instance_id: int, creator_id: int | None = None):
    return None


async def mark_instance_done(instance_id: int, creator_id: int | None = None) -> bool:
    return False
