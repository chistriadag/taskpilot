from datetime import date

from ..db import list_recurring_tasks, list_today_tasks  # list_today_tasks = one-time for date (instances later)


async def ensure_instances_for_user(user_id: int, days_ahead: int = 14) -> None:
    """
    В твоей текущей версии базы нет функции upsert_task_instance,
    поэтому здесь пока ничего не создаём.

    ВАЖНО: оставляем функцию async, чтобы today.py мог её await-ить,
    и чтобы не было 'coroutine was never awaited'.
    """
    return


async def get_today_tasks_for_user(user_id: int, on_date: date):
    """
    Берём задачи на указанную дату из БД (пока только разовые; инстансы регулярных — позже).
    """
    return await list_today_tasks(user_id, on_date.isoformat())
