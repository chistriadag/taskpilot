from __future__ import annotations

from datetime import datetime

# --- helpers ---

def short_text(text: str, max_len: int = 40) -> str:
    text = (text or "").strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


def format_deadline_iso(iso_dt) -> str | None:
    """
    Раньше тут был datetime.fromisoformat(iso_dt) и падало,
    когда iso_dt был datetime, а не строкой.

    Теперь принимаем:
    - datetime -> ок
    - str -> парсим ISO
    - None/пусто -> None
    """
    if not iso_dt:
        return None

    if isinstance(iso_dt, datetime):
        dt = iso_dt
    elif isinstance(iso_dt, str):
        s = iso_dt.strip()
        if not s:
            return None
        # поддержим ISO со "Z"
        s = s.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
    else:
        # неожиданный тип — не падаем
        return None

    return dt.strftime("%d.%m.%Y %H:%M")


def recurring_desc_from_row(row: dict) -> str:
    """
    У тебя регулярки пока в БД хранятся примитивно (is_recurring),
    так что делаем безопасный плейсхолдер.
    """
    # если в будущем добавишь recur_mode/interval/weekdays — тут расширим
    return "регулярно"


def recurring_desc_from_draft(draft: dict) -> str:
    return "регулярно"
