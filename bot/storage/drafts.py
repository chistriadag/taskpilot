# Простое хранилище черновиков в памяти процесса
draft_tasks: dict[int, dict] = {}


def get_draft(user_id: int) -> dict | None:
    return draft_tasks.get(user_id)


def set_draft(user_id: int, data: dict) -> None:
    draft_tasks[user_id] = data


def clear_draft(user_id: int) -> None:
    draft_tasks.pop(user_id, None)
