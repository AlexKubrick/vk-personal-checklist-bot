import re
from datetime import datetime

from app import db
from app.core.phrases import INVALID_DATE_TEXT, INVALID_TIME_TEXT


def parse_time(value: str) -> str:
    value = value.strip()

    if not re.fullmatch(r"\d{1,2}[:.]\d{2}", value):
        raise ValueError(INVALID_TIME_TEXT)

    value = value.replace(".", ":")

    hour, minute = map(int, value.split(":"))

    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(INVALID_TIME_TEXT)

    return f"{hour:02d}:{minute:02d}"


def looks_like_time(value: str) -> bool:
    return re.fullmatch(r"\d{1,2}[:.]\d{2}", value.strip()) is not None


def parse_date(value: str):
    value = value.strip()

    try:
        if re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", value):
            return datetime.strptime(value, "%d.%m.%Y").date()

        if re.fullmatch(r"\d{2}\.\d{2}", value):
            current_year = db.now_dt().year
            return datetime.strptime(
                f"{value}.{current_year}",
                "%d.%m.%Y"
            ).date()

    except ValueError:
        raise ValueError(INVALID_DATE_TEXT)

    raise ValueError(INVALID_DATE_TEXT)


def looks_like_date(value: str) -> bool:
    return (
        re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", value.strip()) is not None
        or re.fullmatch(r"\d{2}\.\d{2}", value.strip()) is not None
    )


def parse_display_numbers(parts):
    if len(parts) < 2:
        return None

    numbers = []

    for value in parts[1:]:
        if not value.isdigit():
            return None

        number = int(value)

        if number < 1:
            return None

        if number not in numbers:
            numbers.append(number)

    return numbers