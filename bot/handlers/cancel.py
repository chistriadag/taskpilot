from __future__ import annotations

from contextlib import suppress

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from ..keyboards import main_menu_kb
from ..storage.drafts import clear_draft


router = Router()


@router.callback_query(F.data == "cancel")
async def cancel_fsm(cb: CallbackQuery, state: FSMContext | None = None) -> None:
    await cb.answer()

    # Пытаемся погасить текущую inline-клавиатуру, если она есть
    with suppress(TelegramBadRequest):
        if cb.message:
            await cb.message.edit_reply_markup(reply_markup=None)

    # Мягко очищаем FSM-состояние (если оно подключено)
    if state is not None:
        with suppress(Exception):
            await state.clear()

    # Мягко очищаем draft (если хранилище доступно)
    with suppress(Exception):
        user_id = cb.from_user.id
        clear_draft(user_id)

    if cb.message:
        await cb.message.answer("Ок, отменено", reply_markup=main_menu_kb())

