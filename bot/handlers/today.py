from __future__ import annotations

from datetime import datetime, date

from aiogram import Router, F
from aiogram.types import Message, InlineKeyboardMarkup

from ..db import list_tasks
from ..keyboards import panel_menu_kb
from ..ui.panel import render_panel

router = Router()


def _is_today_one_time(deadline_dt) -> bool:
    if not deadline_dt:
        return False

    if isinstance(deadline_dt, datetime):
        return deadline_dt.date() == date.today()

    if isinstance(deadline_dt, str):
        s = deadline_dt.strip()
        for fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M",
        ):
            try:
                return datetime.strptime(s, fmt).date() == date.today()
            except ValueError:
                continue

    return False


def _merge_kbs(*kbs: InlineKeyboardMarkup | None) -> InlineKeyboardMarkup | None:
    rows = []
    for kb in kbs:
        if not kb:
            continue
        rows.extend(kb.inline_keyboard)
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None


async def build_today_screen(user_id: int) -> tuple[str, InlineKeyboardMarkup | None]:
    rows = await list_tasks(user_id, limit=200)
    rows = rows or []

    today_rows = []

    for r in rows:
        if r.get("status") == "done":
            continue

        if r.get("task_type") == "one_time":
            if _is_today_one_time(r.get("deadline_dt")):
                today_rows.append(r)
        else:
            # как у тебя было: пока без инстансов регулярные считаем “показываем активные”
            today_rows.append(r)

    if not today_rows:
        text = "📅 Сегодня: задач нет ✅"
        return text, panel_menu_kb(collapsed=False)

    lines = ["📅 Сегодня:", ""]

    for r in today_rows[:30]:
        tid = int(r["id"])
        status = "✅" if r.get("status") == "done" else "🟡"
        text_task = (r.get("text") or "").strip()
        tm = r.get("time_hm") or ""

        if r.get("task_type") == "one_time":
            lines.append(f"{status} #{tid} · разовая")
        else:
            if tm:
                lines.append(f"{status} #{tid} · регулярная · {tm}")
            else:
                lines.append(f"{status} #{tid} · регулярная")

        lines.append(text_task)
        lines.append("")

    text = "\n".join(lines).strip()
    kb = panel_menu_kb(collapsed=False)
    return text, kb


# Fallback для ReplyKeyboard “📅 Сегодня”
# ВАЖНО: не создаём новых сообщений, рисуем в панели
@router.message(F.text.in_(["📅 Сегодня", "Сегодня"]))
async def today_view(message: Message):
    user_id = message.from_user.id
    text, kb = await build_today_screen(user_id)

    await render_panel(
        bot=message.bot,
        chat_id=message.chat.id,
        user_id=user_id,
        text=text,
        reply_markup=kb,
    )
