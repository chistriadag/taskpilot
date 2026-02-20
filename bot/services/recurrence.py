import calendar
from datetime import datetime, timedelta


def add_months(dt: datetime, months: int) -> datetime:
    y = dt.year + (dt.month - 1 + months) // 12
    m = (dt.month - 1 + months) % 12 + 1
    last_day = calendar.monthrange(y, m)[1]
    day = min(dt.day, last_day)
    return dt.replace(year=y, month=m, day=day)


def compute_next_run_from_draft(draft: dict) -> datetime | None:
    """
    Превью ближайшего выполнения для регулярной задачи.
    (Это ещё не планировщик — просто UX)
    """
    if draft.get("task_type") != "recurring":
        return None
    if "time_hm" not in draft:
        return None

    hh, mm = map(int, draft["time_hm"].split(":"))
    now = datetime.now()
    mode = draft.get("recur_mode")

    if mode == "daily":
        candidate = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if candidate < now:
            candidate += timedelta(days=1)
        return candidate

    if mode == "every_n_days":
        candidate = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if candidate < now:
            candidate += timedelta(days=1)
        return candidate

    if mode == "weekdays":
        days = sorted(set(draft.get("weekdays", [])))
        if not days:
            return None
        for delta in range(0, 14):
            d = (now + timedelta(days=delta)).date()
            if d.weekday() in days:
                candidate = datetime(d.year, d.month, d.day, hh, mm)
                if candidate >= now:
                    return candidate
        return None

    if mode == "monthly_day":
        dom = int(draft.get("day_of_month", 1))
        y, m = now.year, now.month
        last_day = calendar.monthrange(y, m)[1]
        day = min(dom, last_day)
        candidate = datetime(y, m, day, hh, mm)
        if candidate < now:
            candidate = add_months(candidate, 1)
            y2, m2 = candidate.year, candidate.month
            last2 = calendar.monthrange(y2, m2)[1]
            day2 = min(dom, last2)
            candidate = datetime(y2, m2, day2, hh, mm)
        return candidate

    # every_n_weeks / every_n_months — пока превью “ближайшее по времени”
    candidate = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if candidate < now:
        candidate += timedelta(days=1)
    return candidate
