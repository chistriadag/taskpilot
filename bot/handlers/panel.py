from __future__ import annotations

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramBadRequest

from ..ui.panel import render_panel
from ..keyboards import panel_menu_kb
from ..storage.ui_state import set_last_screen, get_last_screen
from ..storage.drafts import clear_draft, set_draft
from ..db import create_link_code

router = Router()


async def _safe_answer(cb: CallbackQuery) -> None:
    try:
        await cb.answer()
    except TelegramBadRequest:
        # например: query is too old / invalid
        pass


async def _render_home(bot, chat_id: int, user_id: int) -> None:
    await render_panel(
        bot=bot,
        chat_id=chat_id,
        user_id=user_id,
        text="Главное меню. Выбери действие:",
        reply_markup=panel_menu_kb(collapsed=False),
    )


@router.message(F.text == "/start")
async def start_panel(message: Message, state: FSMContext):
    await state.clear()
    await _render_home(message.bot, message.chat.id, message.from_user.id)


@router.message(F.text == "/link")
async def link_for_dashboard(message: Message):
    """Выдаёт код для входа на веб-дашборд (действует 10 минут)."""
    user_id = message.from_user.id
    try:
        code = await create_link_code(user_id, ttl_minutes=10)
        await message.answer(
            f"Код для входа на дашборд: <b>{code}</b>\n\n"
            "Действует 10 минут. Введи его на сайте дашборда.",
            parse_mode="HTML",
        )
    except Exception as e:
        err = str(e).strip()
        if "tenant" in err.lower() or "user not found" in err.lower():
            msg = (
                "Ошибка подключения к БД: не найден проект или пользователь.\n\n"
                "Если используешь Supabase: возьми строку подключения в проекте "
                "(Settings → Database → Connection string, режим Session или Transaction). "
                "Убедись, что подставлен пароль от БД (не anon key)."
            )
        else:
            msg = f"Ошибка: {err}\n\nПроверь DATABASE_URL в .env и что БД доступна."
        await message.answer(msg)


@router.callback_query(F.data.startswith("panel:"))
async def panel_actions(cb: CallbackQuery, state: FSMContext):
    await _safe_answer(cb)

    user_id = cb.from_user.id
    chat_id = cb.message.chat.id if cb.message else cb.from_user.id
    action = cb.data.split(":", 1)[1]

    if action == "my":
        # импорт внутри — чтобы избежать циклических импортов
        from .my_tasks import build_my_tasks_screen

        text, kb = await build_my_tasks_screen(user_id)
        await render_panel(cb.bot, chat_id, user_id, text=text, reply_markup=kb)
        return

    if action == "today":
        from .today import build_today_screen

        text, kb = await build_today_screen(user_id)
        await render_panel(cb.bot, chat_id, user_id, text=text, reply_markup=kb)
        return

    if action == "create":
        clear_draft(user_id)
        set_draft(user_id, {"step": "text"})
        await render_panel(
            cb.bot,
            chat_id,
            user_id,
            text=(
                "Ок! Напиши текст задачи одним сообщением в чат.\n\n"
                "Пример: «Сфотографируй витрину и отправь фото»"
            ),
            reply_markup=panel_menu_kb(collapsed=False),
        )
        return

    if action == "collapse":
        # сохраняем текущий экран (текст + клавиатуру), чтобы потом вернуть
        if cb.message:
            set_last_screen(user_id, cb.message.text or "", cb.message.reply_markup)

        await render_panel(
            cb.bot,
            chat_id,
            user_id,
            text="✅ Свернуто. Нажми «Развернуть».",
            reply_markup=panel_menu_kb(collapsed=True),
        )
        return

    if action == "expand":
        data = get_last_screen(user_id)
        if data:
            await render_panel(
                cb.bot,
                chat_id,
                user_id,
                text=data["text"],
                reply_markup=data["markup"],
            )
        else:
            await _render_home(cb.bot, chat_id, user_id)
        return

    await render_panel(
        cb.bot,
        chat_id,
        user_id,
        text=f"Неизвестно: {action}",
        reply_markup=panel_menu_kb(collapsed=False),
    )
