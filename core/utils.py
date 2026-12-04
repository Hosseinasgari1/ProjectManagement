from datetime import date, datetime
import jdatetime
from django.utils import timezone


PERSIAN_TO_ASCII = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')


def normalize_digits(value: str) -> str:
    if not value:
        return ''
    return str(value).translate(PERSIAN_TO_ASCII).strip()


def parse_date_input(value):
    """Parse either a Jalali date (1405/02/15 or 1405-02-15) or Gregorian date (2026-05-05)."""
    if not value:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    raw = normalize_digits(str(value)).replace('-', '/')
    parts = raw.split('/')
    if len(parts) != 3:
        raise ValueError(f"فرمت تاریخ نامعتبر است: {value}")
    y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
    if 1300 <= y <= 1599:
        return jdatetime.date(y, m, d).togregorian()
    return date(y, m, d)


def to_jalali_str(value, fmt='%Y/%m/%d'):
    if not value:
        return '—'
    if isinstance(value, datetime):
        if timezone.is_aware(value):
            value = timezone.localtime(value)
        j = jdatetime.datetime.fromgregorian(datetime=value)
        return j.strftime(fmt)
    if isinstance(value, date):
        j = jdatetime.date.fromgregorian(date=value)
        return j.strftime(fmt)
    return str(value)


def format_rial(value):
    if value is None:
        return '0'
    try:
        num = int(round(value))
        return f"{num:,}"
    except (TypeError, ValueError):
        return str(value)
