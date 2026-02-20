from __future__ import annotations

from datetime import datetime, timedelta
from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

WEEKDAY_LABELS = {
    0: "Пн",
    1: "Вт",
    2: "Ср",
    3: "Чт",
    4: "Пт",
    5: "Сб",
    6: "Вс",
}


# =========================
# Reply keyboards
# =========================

def main_menu_kb() -> ReplyKeyboardMarkup:
    """
    Главное меню (ReplyKeyboard).
    """
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📅 Сегодня")],
            [KeyboardButton(text="➕ Поставить задачу")],
            [KeyboardButton(text="📋 Мои задачи"), KeyboardButton(text="⚙️ Настройки")],
            [KeyboardButton(text="🧹 Очистить чат")],
        ],
        resize_keyboard=True,
    )


# =========================
# Inline keyboards: create task flow
# =========================


def with_cancel(kb: InlineKeyboardMarkup) -> InlineKeyboardMarkup:
    """
    Добавляет к переданной inline-клавиатуре универсальную кнопку отмены.
    """
    rows = [list(row) for row in kb.inline_keyboard]
    rows.append([InlineKeyboardButton(text="❌ Отмена", callback_data="cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def task_type_inline_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Разовая ✅", callback_data="type:one_time"),
                InlineKeyboardButton(text="Регулярная 🔁", callback_data="type:recurring"),
            ]
        ]
    )
    return with_cancel(kb)


def date_inline_kb() -> InlineKeyboardMarkup:
    today = datetime.now().date()
    tomorrow = today + timedelta(days=1)
    after = today + timedelta(days=2)

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"Сегодня ({today.strftime('%d.%m')})",
                    callback_data=f"date:{today.isoformat()}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"Завтра ({tomorrow.strftime('%d.%m')})",
                    callback_data=f"date:{tomorrow.isoformat()}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"Послезавтра ({after.strftime('%d.%m')})",
                    callback_data=f"date:{after.isoformat()}",
                )
            ],
            [InlineKeyboardButton(text="📅 Другая дата…", callback_data="date:manual")],
        ]
    )
    return with_cancel(kb)


def time_inline_kb() -> InlineKeyboardMarkup:
    times = ["10:00", "12:00", "14:00", "16:00", "18:00", "20:00"]
    rows: list[list[InlineKeyboardButton]] = []

    for i in range(0, len(times), 2):
        pair = times[i:i + 2]
        rows.append([InlineKeyboardButton(text=t, callback_data=f"time:{t}") for t in pair])

    rows.append([InlineKeyboardButton(text="🕒 Другое время…", callback_data="time:manual")])
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    return with_cancel(kb)


def recur_mode_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Ежедневно", callback_data="recur:daily")],
            [InlineKeyboardButton(text="По дням недели (Пн/Чт…)", callback_data="recur:weekdays")],
            [
                InlineKeyboardButton(text="Раз в N дней", callback_data="recur:every_n_days"),
                InlineKeyboardButton(text="1 раз в неделю", callback_data="recur:weekly_1"),
            ],
            [
                InlineKeyboardButton(text="Раз в N недель", callback_data="recur:every_n_weeks"),
                InlineKeyboardButton(text="1 раз в месяц", callback_data="recur:monthly_1"),
            ],
            [InlineKeyboardButton(text="Раз в N месяцев", callback_data="recur:every_n_months")],
            [InlineKeyboardButton(text="День месяца (например 5-го)", callback_data="recur:monthly_day")],
        ]
    )
    return with_cancel(kb)


def interval_quick_kb(kind: str) -> InlineKeyboardMarkup:
    """
    kind: "days" | "weeks" | "months"
    """
    if kind == "days":
        options = [1, 2, 3, 7, 14, 30]
    elif kind == "weeks":
        options = [1, 2, 3, 4, 8]
    else:
        options = [1, 2, 3, 6, 12]

    rows: list[list[InlineKeyboardButton]] = []
    for i in range(0, len(options), 3):
        chunk = options[i:i + 3]
        rows.append([InlineKeyboardButton(text=str(n), callback_data=f"int:{kind}:{n}") for n in chunk])

    rows.append([InlineKeyboardButton(text="✍️ Ввести другое число…", callback_data=f"int:{kind}:manual")])
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    return with_cancel(kb)


def weekdays_picker_kb(selected: list[int]) -> InlineKeyboardMarkup:
    selected_set = set(selected or [])

    row1: list[InlineKeyboardButton] = []
    for d in [0, 1, 2, 3]:
        mark = "✅ " if d in selected_set else ""
        row1.append(InlineKeyboardButton(text=f"{mark}{WEEKDAY_LABELS[d]}", callback_data=f"wd:toggle:{d}"))

    row2: list[InlineKeyboardButton] = []
    for d in [4, 5, 6]:
        mark = "✅ " if d in selected_set else ""
        row2.append(InlineKeyboardButton(text=f"{mark}{WEEKDAY_LABELS[d]}", callback_data=f"wd:toggle:{d}"))

    actions = [
        InlineKeyboardButton(text="Готово ✅", callback_data="wd:done"),
        InlineKeyboardButton(text="Сброс", callback_data="wd:clear"),
    ]
    kb = InlineKeyboardMarkup(inline_keyboard=[row1, row2, actions])
    return with_cancel(kb)


def day_of_month_kb() -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    nums = list(range(1, 29))

    for i in range(0, len(nums), 7):
        chunk = nums[i:i + 7]
        rows.append([InlineKeyboardButton(text=str(n), callback_data=f"dom:{n}") for n in chunk])

    rows.append([InlineKeyboardButton(text="✍️ Ввести 1–31 вручную…", callback_data="dom:manual")])
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    return with_cancel(kb)


# =========================
# Inline keyboards: tasks / today lists
# =========================

def my_tasks_list_kb(task_ids: list[int]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for tid in task_ids:
        rows.append([InlineKeyboardButton(text=f"Открыть #{tid}", callback_data=f"task:view:{tid}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def task_actions_kb(task_id: int, task_type: str, status: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    # отмечать выполненной сейчас разрешаем только разовые, т.к. у тебя mark_done = delete
    if status != "done" and task_type == "one_time":
        rows.append([InlineKeyboardButton(text="✅ Выполнено", callback_data=f"task:done:{task_id}")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад к списку", callback_data="task:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def today_list_kb(instance_ids: list[int]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for iid in instance_ids:
        rows.append([InlineKeyboardButton(text=f"Открыть выполнение #{iid}", callback_data=f"inst:view:{iid}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def instance_actions_kb(instance_id: int, status: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if status != "done":
        rows.append([InlineKeyboardButton(text="✅ Выполнено", callback_data=f"inst:done:{instance_id}")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад (Сегодня)", callback_data="inst:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def collapse_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🧹 Свернуть", callback_data="ui:collapse")],
        ]
    )


def expand_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔽 Развернуть", callback_data="ui:expand")],
        ]
    )


def panel_menu_kb(collapsed: bool = False) -> InlineKeyboardMarkup:
    """
    Главное меню панели (inline).
    """
    if collapsed:
        # Свернутое состояние: только одна кнопка "Развернуть"
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="⤴️ Развернуть", callback_data="panel:expand"),
                ]
            ]
        )

    # Полное меню: 2 ряда по 2 кнопки
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📅 Сегодня", callback_data="panel:today"),
                InlineKeyboardButton(text="📋 Мои задачи", callback_data="panel:my"),
            ],
            [
                InlineKeyboardButton(text="➕ Поставить задачу", callback_data="panel:create"),
                InlineKeyboardButton(text="⤵️ Свернуть", callback_data="panel:collapse"),
            ],
        ]
    )
