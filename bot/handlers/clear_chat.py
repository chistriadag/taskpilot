from aiogram import Router, F
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.exceptions import TelegramBadRequest

from ..ui.panel import delete_panel_and_resend

router = Router()


def clear_confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, очистить", callback_data="clear:yes")],
        [InlineKeyboardButton(text="✖️ Отмена", callback_data="clear:no")],
    ])


@router.message(F.text == "🧹 Очистить чат")
async def clear_chat_ask(message: Message):
    await message.answer(
        "🧹 Очистить чат: удалю панель бота и покажу новую.\nПродолжить?",
        reply_markup=clear_confirm_kb(),
    )


@router.callback_query(F.data.startswith("clear:"))
async def clear_chat_choice(cb: CallbackQuery):
    action = cb.data.split(":", 1)[1]
    await cb.answer()

    if action == "no":
        try:
            if cb.message:
                await cb.message.edit_reply_markup(reply_markup=None)
        except TelegramBadRequest:
            pass
        return

    # Да, очистить: удаляем панель и отправляем новую
    user_id = cb.from_user.id
    chat_id = cb.message.chat.id if cb.message else user_id

    try:
        if cb.message:
            await cb.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    await delete_panel_and_resend(cb.bot, chat_id, user_id)
    await cb.message.answer("✅ Чат очищен. Панель обновлена.")
