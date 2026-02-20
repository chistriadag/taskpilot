from __future__ import annotations

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup
from aiogram.exceptions import TelegramBadRequest

from ..db import list_tasks, get_task, mark_done
from ..keyboards import my_tasks_list_kb, task_actions_kb, panel_menu_kb
from ..services.formatters import recurring_desc_from_row, short_text, format_deadline_iso
from ..ui.panel import render_panel

router = Router()


def _normalize_task_type(row: dict) -> str:
    raw = (row.get("task_type") or row.get("type") or row.get("kind") or "").strip().lower()

    if raw in {"one_time", "one-time", "once", "single"}:
        return "one_time"
    if raw in {"recurring", "repeat", "recur"}:
        return "recurring"

    # запасной признак регулярки (если позже добавишь поля)
    if row.get("recur_mode") or row.get("weekdays") or row.get("day_of_month") or row.get("interval"):
        return "recurring"

    # в текущей схеме БД у тебя есть is_recurring
    if row.get("is_recurring") is True:
        return "recurring"

    return "one_time"


def _normalize_status(row: dict) -> str:
    raw = (row.get("status") or "").strip().lower()
    if raw in {"done", "completed", "✅"}:
        return "done"
    return "open"


def _merge_kbs(*kbs: InlineKeyboardMarkup | None) -> InlineKeyboardMarkup | None:
    rows = []
    for kb in kbs:
        if not kb:
            continue
        rows.extend([list(r) for r in kb.inline_keyboard])
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None


def build_tasks_message(rows) -> tuple[str, list[int]]:
    """
    Возвращает (text, ids) для списка задач.
    Пишем БЕЗ Markdown, чтобы любые символы в тексте задачи не ломали сообщение.
    """
    ids: list[int] = []
    lines = ["📋 Мои задачи (последние 15):", ""]

    for r in rows or []:
        try:
            tid = int(r.get("id"))
        except Exception:
            continue

        ids.append(tid)

        task_type = _normalize_task_type(r)
        status = _normalize_status(r)

        ttype_label = "Разовая" if task_type == "one_time" else "Регулярная"
        status_emoji = "✅" if status == "done" else "🟡"

        text_full = (r.get("text") or "").strip()
        text_short = short_text(text_full, 40) if text_full else "(без текста)"

        if task_type == "one_time":
            when = format_deadline_iso(r.get("deadline_dt")) or "—"
            lines.append(f"{status_emoji} #{tid} · {ttype_label} · {when}")
            lines.append(text_short)
        else:
            try:
                desc = recurring_desc_from_row(r)
            except Exception:
                desc = "регулярно"

            tm = r.get("time_hm") or "—"
            lines.append(f"{status_emoji} #{tid} · {ttype_label} · {desc} · {tm}")
            lines.append(text_short)

        lines.append("")

    if not ids:
        return "Пока задач нет. Нажми ➕ Поставить задачу.", []

    return "\n".join(lines).strip(), ids


async def build_my_tasks_screen(user_id: int) -> tuple[str, InlineKeyboardMarkup | None]:
    rows = await list_tasks(user_id, limit=15)
    text, ids = build_tasks_message(rows or [])
    kb = _merge_kbs(my_tasks_list_kb(ids) if ids else None, panel_menu_kb(collapsed=False))
    return text, kb


async def build_task_detail_screen(user_id: int, task_id: int) -> tuple[str, InlineKeyboardMarkup | None]:
    row = await get_task(task_id, user_id)
    if not row:
        return "Задача не найдена (возможно, уже выполнена).", panel_menu_kb(collapsed=False)

    task_type = _normalize_task_type(row)
    status = _normalize_status(row)

    ttype_label = "Разовая" if task_type == "one_time" else "Регулярная"
    status_label = "✅ Выполнено" if status == "done" else "🟡 Открыта"
    text = (row.get("text") or "").strip() or "(без текста)"

    if task_type == "one_time":
        when = format_deadline_iso(row.get("deadline_dt")) or "—"
        body = (
            f"#{row.get('id')}\n"
            f"Тип: {ttype_label}\n"
            f"Статус: {status_label}\n"
            f"Дедлайн: {when}\n\n"
            f"Текст:\n{text}"
        )
    else:
        try:
            desc = recurring_desc_from_row(row)
        except Exception:
            desc = "регулярно"

        tm = row.get("time_hm") or "—"
        body = (
            f"#{row.get('id')}\n"
            f"Тип: {ttype_label}\n"
            f"Статус: {status_label}\n"
            f"Повтор: {desc}\n"
            f"Время: {tm}\n\n"
            f"Текст:\n{text}"
        )

    kb = _merge_kbs(task_actions_kb(int(row.get("id")), task_type, status), panel_menu_kb(collapsed=False))
    return body, kb


async def _safe_answer(cb: CallbackQuery) -> None:
    try:
        await cb.answer()
    except TelegramBadRequest:
        # например: query is too old / invalid
        pass


@router.message(F.text.in_(["📋 Мои задачи", "Мои задачи"]))
async def my_tasks(message: Message):
    user_id = message.from_user.id
    text, kb = await build_my_tasks_screen(user_id)
    await render_panel(
        bot=message.bot,
        chat_id=message.chat.id,
        user_id=user_id,
        text=text,
        reply_markup=kb,
    )


@router.callback_query(F.data.startswith("task:"))
async def task_actions(cb: CallbackQuery):
    await _safe_answer(cb)

    user_id = cb.from_user.id
    parts = (cb.data or "").split(":")
    action = parts[1] if len(parts) > 1 else ""

    if action == "back":
        text, kb = await build_my_tasks_screen(user_id)
        await render_panel(
            bot=cb.bot,
            chat_id=cb.message.chat.id,
            user_id=user_id,
            text=text,
            reply_markup=kb,
        )
        return

    if action == "view":
        if len(parts) < 3:
            await render_panel(
                bot=cb.bot,
                chat_id=cb.message.chat.id,
                user_id=user_id,
                text="Ошибка: некорректная команда.",
                reply_markup=panel_menu_kb(collapsed=False),
            )
            return

        try:
            task_id = int(parts[2])
        except Exception:
            await render_panel(
                bot=cb.bot,
                chat_id=cb.message.chat.id,
                user_id=user_id,
                text="Ошибка: некорректный ID задачи.",
                reply_markup=panel_menu_kb(collapsed=False),
            )
            return

        text, kb = await build_task_detail_screen(user_id, task_id)
        await render_panel(
            bot=cb.bot,
            chat_id=cb.message.chat.id,
            user_id=user_id,
            text=text,
            reply_markup=kb,
        )
        return

    if action == "done":
        if len(parts) < 3:
            await render_panel(
                bot=cb.bot,
                chat_id=cb.message.chat.id,
                user_id=user_id,
                text="Ошибка: некорректная команда.",
                reply_markup=panel_menu_kb(collapsed=False),
            )
            return

        try:
            task_id = int(parts[2])
        except Exception:
            await render_panel(
                bot=cb.bot,
                chat_id=cb.message.chat.id,
                user_id=user_id,
                text="Ошибка: некорректный ID задачи.",
                reply_markup=panel_menu_kb(collapsed=False),
            )
            return

        ok = await mark_done(task_id, user_id)

        # mark_done = DELETE → возвращаемся к списку
        text, kb = await build_my_tasks_screen(user_id)
        prefix = (
            f"✅ Задача #{task_id} отмечена как выполненная.\n\n"
            if ok
            else "Не получилось отметить. Возможно задача уже выполнена.\n\n"
        )
        await render_panel(
            bot=cb.bot,
            chat_id=cb.message.chat.id,
            user_id=user_id,
            text=prefix + text,
            reply_markup=kb,
        )
        return

    await render_panel(
        bot=cb.bot,
        chat_id=cb.message.chat.id,
        user_id=user_id,
        text="Неизвестное действие.",
        reply_markup=panel_menu_kb(collapsed=False),
    )
