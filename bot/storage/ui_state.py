from __future__ import annotations

# user_id -> {"text": str, "markup": InlineKeyboardMarkup|None}
_LAST_SCREEN: dict[int, dict] = {}

def set_last_screen(user_id: int, text: str, markup):
    _LAST_SCREEN[user_id] = {"text": text, "markup": markup}

def get_last_screen(user_id: int):
    return _LAST_SCREEN.get(user_id)
