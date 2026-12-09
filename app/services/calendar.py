"""Ish kunlari va muddatlar arifmetikasi (AI-16 uchun deterministik)."""
from __future__ import annotations

import calendar as _cal
from datetime import date, timedelta
from functools import lru_cache

FIXED_HOLIDAYS = {(1, 1): "Yangi yil", (3, 8): "Xotin-qizlar kuni", (3, 21): "Navro'z", (5, 9): "Xotira va qadrlash kuni",
                  (9, 1): "Mustaqillik kuni", (10, 1): "O'qituvchi va murabbiylar kuni", (12, 8): "Konstitutsiya kuni"}


@lru_cache(maxsize=8)
def _db_holidays(cache_key: int) -> frozenset[date]:
    try:
        from app.models.core import Holiday
        return frozenset(Holiday.objects.values_list("date", flat=True))
    except Exception:  # migratsiyadan oldin
        return frozenset()


def holidays_version() -> int:
    try:
        from app.models.core import Holiday
        return Holiday.objects.count()
    except Exception:
        return 0


def is_holiday(d: date) -> bool:
    return (d.month, d.day) in FIXED_HOLIDAYS or d in _db_holidays(holidays_version())


def is_working_day(d: date) -> bool:
    return d.weekday() < 5 and not is_holiday(d)


def add_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    y = d.year + m // 12
    m = m % 12 + 1
    return date(y, m, min(d.day, _cal.monthrange(y, m)[1]))


def add_period(start: date, period: int, unit: str, calendar_type: str = "calendar") -> date:
    """Muddat: boshlanish kunidan keyingi kundan sanaladi; oxirgi kun dam olish kuniga tushsa — keyingi ish kuni."""
    if unit == "working_day" or calendar_type == "working" and unit == "day":
        d = start
        left = period
        while left > 0:
            d += timedelta(days=1)
            if is_working_day(d):
                left -= 1
        return d
    if unit == "day":
        due = start + timedelta(days=period)
    elif unit == "week":
        due = start + timedelta(weeks=period)
    elif unit == "month":
        due = add_months(start, period)
    elif unit == "year":
        due = add_months(start, 12 * period)
    else:
        raise ValueError(f"Noma'lum birlik: {unit}")
    while not is_working_day(due):
        due += timedelta(days=1)
    return due


def working_days_between(a: date, b: date) -> int:
    n, d = 0, a
    while d < b:
        d += timedelta(days=1)
        if is_working_day(d):
            n += 1
    return n
