from aiogram import Router, F
from aiogram.types import CallbackQuery

from ..storage.ui_state import set_last_screen, get_last_screen
from ..keyboards import expand_kb

router = Router()

@router.callback_query(F.data == "ui:collapse")
async def ui_collapse(cb: CallbackQuery):
    user_id = cb.from_user.id

    # сохраняем текущее сообщение (что там было до сворачивания)
    # ВАЖНО: сохраняем именно текст текущего сообщения и его клавиатуру
    set_last_screen(user_id, cb.message.text or "", cb.message.reply_markup)

    await cb.message.edit_text("✅ Свернуто. Чтобы вернуть экран — нажми кнопку ниже.", reply_markup=expand_kb())
    await cb.answer()

@router.callback_query(F.data == "ui:expand")
async def ui_expand(cb: CallbackQuery):
    user_id = cb.from_user.id
    data = get_last_screen(user_id)

    if not data:
        await cb.answer("Нечего разворачивать.", show_alert=True)
        return

    await cb.message.edit_text(data["text"], reply_markup=data["markup"])
    await cb.answer()
