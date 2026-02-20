from __future__ import annotations

from typing import Dict, Optional

from aiogram.exceptions import TelegramBadRequest


# user_id -> message_id панели
panel_message_id_by_user: Dict[int, int] = {}


async def ensure_panel(bot, chat_id: int, user_id: int) -> int:
    """
    Гарантирует наличие "главной панели" для пользователя.
    Возвращает message_id панели.
    """
    from aiogram.exceptions import TelegramBadRequest as _TelegramBadRequest  # локальный алиас на случай прокси-типов

    msg_id: Optional[int] = panel_message_id_by_user.get(user_id)

    if msg_id is not None:
        try:
            # Пробуем мягко отредактировать существующую панель.
            await bot.edit_message_text(
                "Обновление…",
                chat_id=chat_id,
                message_id=msg_id,
            )
            return msg_id
        except _TelegramBadRequest:
            # Сообщение могло быть удалено/устареть — сбрасываем и создаём новое.
            panel_message_id_by_user.pop(user_id, None)

    sent = await bot.send_message(chat_id, "Главное меню", reply_markup=None)
    panel_message_id_by_user[user_id] = sent.message_id
    return sent.message_id


async def render_panel(bot, chat_id: int, user_id: int, text: str, reply_markup=None) -> int:
    """
    Рендерит (перерисовывает) панель для пользователя.
    Если существующее сообщение не удаётся отредактировать, создаёт новое и пробует ещё раз один раз.
    Возвращает актуальный message_id панели.
    """
    from aiogram.exceptions import TelegramBadRequest as _TelegramBadRequest  # локальный алиас

    # Первый проход: пытаемся использовать (и при необходимости создать) панель.
    msg_id = await ensure_panel(bot, chat_id, user_id)

    try:
        await bot.edit_message_text(
            text,
            chat_id=chat_id,
            message_id=msg_id,
            reply_markup=reply_markup,
        )
        return msg_id
    except _TelegramBadRequest:
        # Сообщение панели потеряно/удалено — создаём новое и пробуем ещё раз.
        panel_message_id_by_user.pop(user_id, None)

        sent = await bot.send_message(chat_id, text, reply_markup=reply_markup)
        panel_message_id_by_user[user_id] = sent.message_id
        return sent.message_id


async def delete_panel_and_resend(bot, chat_id: int, user_id: int):
    """
    Удаляет текущее сообщение-панель и отправляет новое (для «Очистить чат»).
    Возвращает message_id новой панели.
    """
    from aiogram.exceptions import TelegramBadRequest as _TelegramBadRequest
    from ..keyboards import panel_menu_kb

    msg_id = panel_message_id_by_user.pop(user_id, None)
    if msg_id is not None:
        try:
            await bot.delete_message(chat_id=chat_id, message_id=msg_id)
        except _TelegramBadRequest:
            pass

    sent = await bot.send_message(
        chat_id,
        "Главное меню. Выбери действие:",
        reply_markup=panel_menu_kb(collapsed=False),
    )
    panel_message_id_by_user[user_id] = sent.message_id
    return sent.message_id

