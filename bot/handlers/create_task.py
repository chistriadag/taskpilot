from __future__ import annotations

from contextlib import suppress
from datetime import datetime

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message, CallbackQuery

from ..db import insert_task_from_draft
from ..keyboards import (
    task_type_inline_kb,
    date_inline_kb,
    time_inline_kb,
    recur_mode_kb,
    interval_quick_kb,
    weekdays_picker_kb,
    day_of_month_kb,
)
from ..services.recurrence import compute_next_run_from_draft
from ..services.formatters import recurring_desc_from_draft
from ..storage.drafts import get_draft, set_draft, clear_draft

router = Router()

# Кнопки меню — чтобы не перехватывать их в обработчике текста
MENU_BUTTONS = {
    "📋 Мои задачи", "Мои задачи",
    "⚙️ Настройки", "Настройки",
    "➕ Поставить задачу", "Поставить задачу",
    "📅 Сегодня", "Сегодня",
}


def _safe_text(draft: dict) -> str:
    return (draft.get("text") or "").strip() or "(без текста)"


def _validate_date_not_past(d) -> bool:
    return d >= datetime.now().date()


def _validate_deadline_not_past(dt) -> bool:
    return dt >= datetime.now()


async def _cb_answer(cb: CallbackQuery, *args, **kwargs) -> None:
    """Безопасный ответ на callback (не падаем на 'query is too old')."""
    with suppress(TelegramBadRequest):
        await cb.answer(*args, **kwargs)


async def _drop_prev_inline_kb(bot, chat_id: int, user_id: int) -> None:
    """
    Гасим предыдущую inline-клавиатуру сценария, чтобы пользователь не тыкал в протухшие кнопки.
    """
    prev = get_draft(user_id) or {}
    prev_msg_id = prev.get("last_kb_msg_id")
    if prev_msg_id:
        with suppress(TelegramBadRequest):
            await bot.edit_message_reply_markup(
                chat_id=chat_id,
                message_id=int(prev_msg_id),
                reply_markup=None,
            )


async def _send_kb(message: Message, user_id: int, draft: dict, text: str, kb) -> None:
    """
    Отправляет сообщение с inline-клавиатурой и запоминает message_id этой клавиатуры в draft.
    """
    sent = await message.answer(text, reply_markup=kb)
    draft["last_kb_msg_id"] = sent.message_id
    set_draft(user_id, draft)


async def _finish_and_clear_kb(message_or_cb, user_id: int) -> None:
    """
    При завершении сценария гасим последнюю клавиатуру (если осталась),
    чтобы не было “залипания” кнопок.
    """
    draft = get_draft(user_id) or {}
    msg_id = draft.get("last_kb_msg_id")
    if msg_id:
        with suppress(TelegramBadRequest):
            await message_or_cb.bot.edit_message_reply_markup(
                chat_id=message_or_cb.chat.id if isinstance(message_or_cb, Message) else message_or_cb.message.chat.id,
                message_id=int(msg_id),
                reply_markup=None,
            )


# =========================
# START: Поставить задачу
# =========================

@router.message(F.text.in_(["➕ Поставить задачу", "Поставить задачу"]))
async def create_task_start(message: Message):
    user_id = message.from_user.id

    # Гасим прошлую клавиатуру, если пользователь перезапускает сценарий
    await _drop_prev_inline_kb(message.bot, message.chat.id, user_id)

    # Полный сброс черновика
    clear_draft(user_id)
    set_draft(user_id, {"step": "text"})

    await message.answer(
        "Ок! Напиши текст задачи одним сообщением.\n\n"
        "Пример: «Сфотографируй витрину и отправь фото»"
    )


# =========================
# TEXT INPUTS (по шагам)
# =========================

@router.message(
    F.text
    & ~F.text.contains("Мои задачи")
    & ~F.text.contains("Сегодня")
    & ~F.text.contains("Поставить задачу")
    & ~F.text.contains("Настройки")
)
async def create_task_text_flow(message: Message):
    user_id = message.from_user.id
    text = (message.text or "").strip()

    # не вмешиваемся в меню/кнопки
    if text in MENU_BUTTONS:
        return

    draft = get_draft(user_id)
    if not draft:
        return

    step = draft.get("step")

    # 1) Текст задачи
    if step == "text":
        draft["text"] = text
        draft["step"] = "type"
        set_draft(user_id, draft)

        await _send_kb(message, user_id, draft, "Это разовая задача или регулярная?", task_type_inline_kb())
        return

    # 2) Разовая: ручной ввод даты
    if step == "date_manual":
        try:
            dt_date = datetime.strptime(text, "%d.%m.%Y").date()
        except ValueError:
            await message.answer(
                "Не понял формат даты ❌\n\n"
                "Отправь дату так: ДД.ММ.ГГГГ\n"
                "Пример: 07.02.2026"
            )
            return

        if not _validate_date_not_past(dt_date):
            await message.answer("Нельзя ставить дедлайн на прошедшую дату ❌\nВыбери дату начиная с сегодня.")
            return

        draft["date_iso"] = dt_date.isoformat()
        draft["step"] = "time"
        set_draft(user_id, draft)

        await _send_kb(message, user_id, draft, "Теперь выбери время:", time_inline_kb())
        return

    # 3) Разовая: ручной ввод времени
    if step == "time_manual":
        try:
            tm = datetime.strptime(text, "%H:%M").time()
        except ValueError:
            await message.answer(
                "Не понял формат времени ❌\n\n"
                "Отправь время так: ЧЧ:ММ\n"
                "Пример: 18:00"
            )
            return

        if "date_iso" not in draft:
            draft["step"] = "date"
            set_draft(user_id, draft)
            await _send_kb(message, user_id, draft, "Сначала выбери дату дедлайна:", date_inline_kb())
            return

        iso_date = draft["date_iso"]
        deadline_dt = datetime.strptime(f"{iso_date} {tm.strftime('%H:%M')}", "%Y-%m-%d %H:%M")

        if not _validate_deadline_not_past(deadline_dt):
            await message.answer(
                "Нельзя ставить дедлайн в прошлом ❌\n\n"
                "Если дата сегодня — выбери время позже текущего.\n"
                "Либо выбери другую дату."
            )
            return

        draft["task_type"] = "one_time"
        draft["time_hm"] = tm.strftime("%H:%M")
        draft["deadline_dt"] = deadline_dt
        draft["deadline"] = deadline_dt.strftime("%d.%m.%Y %H:%M")
        draft["step"] = "done"
        set_draft(user_id, draft)

        task_text = _safe_text(draft)
        task_id = await insert_task_from_draft(user_id, draft)

        await _finish_and_clear_kb(message, user_id)
        clear_draft(user_id)

        await message.answer(
            "✅ Задача сохранена!\n\n"
            f"ID: #{task_id}\n"
            f"Текст: {task_text}\n"
            "Тип: Разовая\n"
            f"Дедлайн: {deadline_dt.strftime('%d.%m.%Y %H:%M')}\n\n"
            "Открой «📋 Мои задачи», чтобы посмотреть список."
        )
        return

    # 4) Регулярная: ручной ввод интервала
    if step == "recur_interval_manual":
        if not text.isdigit():
            await message.answer("Отправь целое число (например 2, 7, 14).")
            return

        n = int(text)
        if n <= 0 or n > 365:
            await message.answer("Число должно быть в диапазоне 1…365.")
            return

        interval_kind = draft.get("interval_kind")
        mode_map = {"days": "every_n_days", "weeks": "every_n_weeks", "months": "every_n_months"}
        if interval_kind not in mode_map:
            draft["step"] = "recur_mode"
            set_draft(user_id, draft)
            await _send_kb(message, user_id, draft, "Как часто повторяется задача?", recur_mode_kb())
            return

        draft["task_type"] = "recurring"
        draft["recur_mode"] = mode_map[interval_kind]
        draft["interval"] = n
        draft.pop("interval_kind", None)

        draft["step"] = "recur_time"
        set_draft(user_id, draft)
        await _send_kb(message, user_id, draft, "Во сколько выполнять? Выбери время:", time_inline_kb())
        return

    # 5) Регулярная: ручной ввод дня месяца
    if step == "recur_dom_manual":
        if not text.isdigit():
            await message.answer("Отправь число 1…31.")
            return
        dom = int(text)
        if dom < 1 or dom > 31:
            await message.answer("День месяца должен быть 1…31.")
            return

        draft["task_type"] = "recurring"
        draft["recur_mode"] = "monthly_day"
        draft["day_of_month"] = dom
        draft["step"] = "recur_time"
        set_draft(user_id, draft)
        await _send_kb(message, user_id, draft, "Во сколько выполнять? Выбери время:", time_inline_kb())
        return

    # 6) Регулярная: ручной ввод времени
    if step == "recur_time_manual":
        try:
            tm = datetime.strptime(text, "%H:%M").time()
        except ValueError:
            await message.answer(
                "Не понял формат времени ❌\n\n"
                "Отправь время так: ЧЧ:ММ\n"
                "Пример: 18:00"
            )
            return

        draft["task_type"] = "recurring"
        draft["time_hm"] = tm.strftime("%H:%M")
        draft["step"] = "done"
        set_draft(user_id, draft)

        task_text = _safe_text(draft)
        task_id = await insert_task_from_draft(user_id, draft)

        next_dt = compute_next_run_from_draft(draft)
        next_run = next_dt.strftime("%d.%m.%Y %H:%M") if next_dt else "—"
        desc = recurring_desc_from_draft(draft)

        await _finish_and_clear_kb(message, user_id)
        clear_draft(user_id)

        await message.answer(
            "✅ Регулярная задача сохранена!\n\n"
            f"ID: #{task_id}\n"
            f"Текст: {task_text}\n"
            f"Повтор: {desc}\n"
            f"Время: {tm.strftime('%H:%M')}\n"
            f"Ближайшее выполнение: {next_run}\n\n"
            "Открой «📋 Мои задачи», чтобы посмотреть список."
        )
        return


# =========================
# CALLBACKS
# =========================

@router.callback_query(F.data.startswith("type:"))
async def pick_task_type(cb: CallbackQuery):
    user_id = cb.from_user.id
    draft = get_draft(user_id)

    if not draft or draft.get("step") != "type":
        await _cb_answer(cb, "Начни заново: ➕ Поставить задачу", show_alert=True)
        return

    task_type = cb.data.split(":", 1)[1].strip()

    if task_type == "one_time":
        draft["task_type"] = "one_time"
        draft["step"] = "date"
        set_draft(user_id, draft)

        # гасим кнопку, по которой нажали
        with suppress(TelegramBadRequest):
            await cb.message.edit_reply_markup(reply_markup=None)

        await _send_kb(cb.message, user_id, draft, "Выбери дату дедлайна:", date_inline_kb())
        await _cb_answer(cb)
        return

    draft["task_type"] = "recurring"
    draft["step"] = "recur_mode"
    set_draft(user_id, draft)

    with suppress(TelegramBadRequest):
        await cb.message.edit_reply_markup(reply_markup=None)

    await _send_kb(cb.message, user_id, draft, "Как часто повторяется задача?", recur_mode_kb())
    await _cb_answer(cb)


@router.callback_query(F.data.startswith("date:"))
async def pick_date(cb: CallbackQuery):
    user_id = cb.from_user.id
    draft = get_draft(user_id)

    if not draft or draft.get("step") != "date":
        await _cb_answer(cb, "Начни заново: ➕ Поставить задачу", show_alert=True)
        return

    payload = cb.data.split(":", 1)[1]

    if payload == "manual":
        draft["step"] = "date_manual"
        set_draft(user_id, draft)

        with suppress(TelegramBadRequest):
            await cb.message.edit_reply_markup(reply_markup=None)

        await cb.message.answer(
            "Ок, введи дату дедлайна вручную в формате:\n"
            "ДД.ММ.ГГГГ\n\n"
            "Пример: 07.02.2026"
        )
        await _cb_answer(cb)
        return

    try:
        picked_date = datetime.strptime(payload, "%Y-%m-%d").date()
    except ValueError:
        await _cb_answer(cb, "Некорректная дата.", show_alert=True)
        return

    if not _validate_date_not_past(picked_date):
        await cb.message.answer("Нельзя выбрать прошедшую дату ❌\nВыбери дату начиная с сегодня.")
        await _cb_answer(cb)
        return

    draft["date_iso"] = payload
    draft["step"] = "time"
    set_draft(user_id, draft)

    with suppress(TelegramBadRequest):
        await cb.message.edit_reply_markup(reply_markup=None)

    await _send_kb(cb.message, user_id, draft, "Теперь выбери время:", time_inline_kb())
    await _cb_answer(cb)


@router.callback_query(F.data.startswith("time:"))
async def pick_time(cb: CallbackQuery):
    user_id = cb.from_user.id
    draft = get_draft(user_id)
    if not draft:
        await _cb_answer(cb, "Начни заново: ➕ Поставить задачу", show_alert=True)
        return

    payload = cb.data.split(":", 1)[1]
    step = draft.get("step")

    # ---- разовая задача: выбор времени ----
    if step == "time":
        if payload == "manual":
            draft["step"] = "time_manual"
            set_draft(user_id, draft)

            with suppress(TelegramBadRequest):
                await cb.message.edit_reply_markup(reply_markup=None)

            await cb.message.answer(
                "Ок, введи время вручную в формате:\n"
                "ЧЧ:ММ\n\n"
                "Пример: 18:00"
            )
            await _cb_answer(cb)
            return

        if "date_iso" not in draft:
            draft["step"] = "date"
            set_draft(user_id, draft)
            await _send_kb(cb.message, user_id, draft, "Сначала выбери дату дедлайна:", date_inline_kb())
            await _cb_answer(cb)
            return

        iso_date = draft["date_iso"]
        try:
            deadline_dt = datetime.strptime(f"{iso_date} {payload}", "%Y-%m-%d %H:%M")
        except ValueError:
            await _cb_answer(cb, "Некорректное время.", show_alert=True)
            return

        if not _validate_deadline_not_past(deadline_dt):
            await cb.message.answer(
                "Нельзя ставить дедлайн в прошлом ❌\n\n"
                "Если дата сегодня — выбери время позже текущего.\n"
                "Либо выбери другую дату."
            )
            await _cb_answer(cb)
            return

        draft["task_type"] = "one_time"
        draft["time_hm"] = payload
        draft["deadline_dt"] = deadline_dt
        draft["deadline"] = deadline_dt.strftime("%d.%m.%Y %H:%M")
        draft["step"] = "done"
        set_draft(user_id, draft)

        task_text = _safe_text(draft)
        task_id = await insert_task_from_draft(user_id, draft)

        with suppress(TelegramBadRequest):
            await cb.message.edit_reply_markup(reply_markup=None)

        await _finish_and_clear_kb(cb, user_id)
        clear_draft(user_id)

        await cb.message.answer(
            "✅ Задача сохранена!\n\n"
            f"ID: #{task_id}\n"
            f"Текст: {task_text}\n"
            "Тип: Разовая\n"
            f"Дедлайн: {deadline_dt.strftime('%d.%m.%Y %H:%M')}\n\n"
            "Открой «📋 Мои задачи», чтобы посмотреть список."
        )
        await _cb_answer(cb)
        return

    # ---- регулярная задача: выбор времени ----
    if step == "recur_time":
        if payload == "manual":
            draft["step"] = "recur_time_manual"
            set_draft(user_id, draft)

            with suppress(TelegramBadRequest):
                await cb.message.edit_reply_markup(reply_markup=None)

            await cb.message.answer(
                "Ок, введи время вручную в формате:\n"
                "ЧЧ:ММ\n\n"
                "Пример: 18:00"
            )
            await _cb_answer(cb)
            return

        draft["task_type"] = "recurring"
        draft["time_hm"] = payload
        draft["step"] = "done"
        set_draft(user_id, draft)

        task_text = _safe_text(draft)
        task_id = await insert_task_from_draft(user_id, draft)

        next_dt = compute_next_run_from_draft(draft)
        next_run = next_dt.strftime("%d.%m.%Y %H:%M") if next_dt else "—"
        desc = recurring_desc_from_draft(draft)

        with suppress(TelegramBadRequest):
            await cb.message.edit_reply_markup(reply_markup=None)

        await _finish_and_clear_kb(cb, user_id)
        clear_draft(user_id)

        await cb.message.answer(
            "✅ Регулярная задача сохранена!\n\n"
            f"ID: #{task_id}\n"
            f"Текст: {task_text}\n"
            f"Повтор: {desc}\n"
            f"Время: {payload}\n"
            f"Ближайшее выполнение: {next_run}\n\n"
            "Открой «📋 Мои задачи», чтобы посмотреть список."
        )
        await _cb_answer(cb)
        return

    await _cb_answer(cb, "Эти кнопки уже неактуальны. Нажми ➕ Поставить задачу.", show_alert=True)


@router.callback_query(F.data.startswith("recur:"))
async def pick_recur_mode(cb: CallbackQuery):
    user_id = cb.from_user.id
    draft = get_draft(user_id)

    if not draft or draft.get("step") != "recur_mode":
        await _cb_answer(cb, "Начни заново: ➕ Поставить задачу", show_alert=True)
        return

    key = cb.data.split(":", 1)[1].strip()
    draft["task_type"] = "recurring"

    # гасим клавиатуру режима
    with suppress(TelegramBadRequest):
        await cb.message.edit_reply_markup(reply_markup=None)

    if key == "daily":
        draft["recur_mode"] = "daily"
        draft.pop("interval", None)
        draft.pop("weekdays", None)
        draft.pop("day_of_month", None)
        draft["step"] = "recur_time"
        set_draft(user_id, draft)
        await _send_kb(cb.message, user_id, draft, "Во сколько выполнять каждый день?", time_inline_kb())
        await _cb_answer(cb)
        return

    if key == "weekdays":
        draft["recur_mode"] = "weekdays"
        draft["weekdays"] = []
        draft["step"] = "recur_weekdays_pick"
        set_draft(user_id, draft)
        await _send_kb(
            cb.message,
            user_id,
            draft,
            "Выбери дни недели (можно несколько), затем нажми «Готово ✅».",
            weekdays_picker_kb([]),
        )
        await _cb_answer(cb)
        return

    if key == "weekly_1":
        draft["recur_mode"] = "every_n_weeks"
        draft["interval"] = 1
        draft["step"] = "recur_time"
        set_draft(user_id, draft)
        await _send_kb(cb.message, user_id, draft, "Ок, раз в неделю. Во сколько выполнять?", time_inline_kb())
        await _cb_answer(cb)
        return

    if key == "monthly_1":
        draft["recur_mode"] = "monthly_day"
        draft["interval"] = 1
        draft["step"] = "recur_dom_pick"
        set_draft(user_id, draft)
        await _send_kb(cb.message, user_id, draft, "Ок, 1 раз в месяц. Выбери день месяца:", day_of_month_kb())
        await _cb_answer(cb)
        return

    if key in {"every_n_days", "every_n_weeks", "every_n_months"}:
        kind_map = {
            "every_n_days": "days",
            "every_n_weeks": "weeks",
            "every_n_months": "months",
        }
        interval_kind = kind_map[key]
        draft["interval_kind"] = interval_kind
        draft["step"] = "recur_interval_pick"
        set_draft(user_id, draft)

        title = {
            "days": "Раз в сколько дней?",
            "weeks": "Раз в сколько недель?",
            "months": "Раз в сколько месяцев?",
        }[interval_kind]

        await _send_kb(cb.message, user_id, draft, title, interval_quick_kb(interval_kind))
        await _cb_answer(cb)
        return

    if key == "monthly_day":
        draft["recur_mode"] = "monthly_day"
        draft["step"] = "recur_dom_pick"
        set_draft(user_id, draft)
        await _send_kb(cb.message, user_id, draft, "Выбери день месяца:", day_of_month_kb())
        await _cb_answer(cb)
        return

    await _cb_answer(cb, "Неизвестный режим.", show_alert=True)


@router.callback_query(F.data.startswith("wd:"))
async def weekdays_toggle(cb: CallbackQuery):
    user_id = cb.from_user.id
    draft = get_draft(user_id)

    if not draft or draft.get("step") != "recur_weekdays_pick":
        await _cb_answer(cb, "Начни заново: ➕ Поставить задачу", show_alert=True)
        return

    action = cb.data.split(":", 1)[1]
    current = draft.get("weekdays", [])
    selected = set(current)

    if action.startswith("toggle:"):
        d = int(action.split(":")[1])
        if d in selected:
            selected.remove(d)
        else:
            selected.add(d)

        draft["weekdays"] = sorted(selected)
        set_draft(user_id, draft)

        with suppress(TelegramBadRequest):
            await cb.message.edit_reply_markup(reply_markup=weekdays_picker_kb(draft["weekdays"]))

        await _cb_answer(cb)
        return

    if action == "clear":
        draft["weekdays"] = []
        set_draft(user_id, draft)

        with suppress(TelegramBadRequest):
            await cb.message.edit_reply_markup(reply_markup=weekdays_picker_kb([]))

        await _cb_answer(cb)
        return

    if action == "done":
        if not draft.get("weekdays"):
            await _cb_answer(cb, "Выбери хотя бы один день.", show_alert=True)
            return

        draft["step"] = "recur_time"
        set_draft(user_id, draft)

        with suppress(TelegramBadRequest):
            await cb.message.edit_reply_markup(reply_markup=None)

        await _send_kb(cb.message, user_id, draft, "Теперь выбери время:", time_inline_kb())
        await _cb_answer(cb)
        return

    await _cb_answer(cb)


@router.callback_query(F.data.startswith("int:"))
async def interval_pick(cb: CallbackQuery):
    user_id = cb.from_user.id
    draft = get_draft(user_id)

    if not draft or draft.get("step") != "recur_interval_pick":
        await _cb_answer(cb, "Начни заново: ➕ Поставить задачу", show_alert=True)
        return

    _, kind, val = cb.data.split(":", 2)

    if val == "manual":
        draft["step"] = "recur_interval_manual"
        draft["interval_kind"] = kind
        set_draft(user_id, draft)

        with suppress(TelegramBadRequest):
            await cb.message.edit_reply_markup(reply_markup=None)

        await cb.message.answer("Ок, введи число вручную (например 2, 7, 14).")
        await _cb_answer(cb)
        return

    n = int(val)
    mode_map = {"days": "every_n_days", "weeks": "every_n_weeks", "months": "every_n_months"}

    draft["task_type"] = "recurring"
    draft["recur_mode"] = mode_map[kind]
    draft["interval"] = n
    draft.pop("interval_kind", None)

    draft["step"] = "recur_time"
    set_draft(user_id, draft)

    with suppress(TelegramBadRequest):
        await cb.message.edit_reply_markup(reply_markup=None)

    await _send_kb(cb.message, user_id, draft, "Во сколько выполнять?", time_inline_kb())
    await _cb_answer(cb)


@router.callback_query(F.data.startswith("dom:"))
async def dom_pick(cb: CallbackQuery):
    user_id = cb.from_user.id
    draft = get_draft(user_id)

    if not draft or draft.get("step") != "recur_dom_pick":
        await _cb_answer(cb, "Начни заново: ➕ Поставить задачу", show_alert=True)
        return

    payload = cb.data.split(":", 1)[1]

    if payload == "manual":
        draft["step"] = "recur_dom_manual"
        set_draft(user_id, draft)

        with suppress(TelegramBadRequest):
            await cb.message.edit_reply_markup(reply_markup=None)

        await cb.message.answer("Ок, введи день месяца числом 1–31 (например 5).")
        await _cb_answer(cb)
        return

    dom = int(payload)
    draft["task_type"] = "recurring"
    draft["recur_mode"] = "monthly_day"
    draft["day_of_month"] = dom
    draft["step"] = "recur_time"
    set_draft(user_id, draft)

    with suppress(TelegramBadRequest):
        await cb.message.edit_reply_markup(reply_markup=None)

    await _send_kb(cb.message, user_id, draft, "Теперь выбери время:", time_inline_kb())
    await _cb_answer(cb)
