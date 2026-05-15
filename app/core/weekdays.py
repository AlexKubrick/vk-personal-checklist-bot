from app.core.phrases import UNKNOWN_WEEKDAY_TEXT


WEEKDAYS = {
    "monday": 0,
    "mon": 0,
    "понедельник": 0,
    "пн": 0,

    "tuesday": 1,
    "tue": 1,
    "вторник": 1,
    "вт": 1,

    "wednesday": 2,
    "wed": 2,
    "среда": 2,
    "ср": 2,

    "thursday": 3,
    "thu": 3,
    "четверг": 3,
    "чт": 3,

    "friday": 4,
    "fri": 4,
    "пятница": 4,
    "пт": 4,

    "saturday": 5,
    "sat": 5,
    "суббота": 5,
    "сб": 5,

    "sunday": 6,
    "sun": 6,
    "воскресенье": 6,
    "вс": 6,
}

WEEKDAY_NAMES_RU = {
    0: "понедельник",
    1: "вторник",
    2: "среду",
    3: "четверг",
    4: "пятницу",
    5: "субботу",
    6: "воскресенье",
}

WEEKDAY_NAMES_RU_NOMINATIVE = {
    0: "понедельник",
    1: "вторник",
    2: "среда",
    3: "четверг",
    4: "пятница",
    5: "суббота",
    6: "воскресенье",
}


def parse_weekday(value: str) -> int:
    key = value.strip().lower()

    if key not in WEEKDAYS:
        raise ValueError(UNKNOWN_WEEKDAY_TEXT)

    return WEEKDAYS[key]


def try_parse_weekday(value: str):
    try:
        return parse_weekday(value)
    except ValueError:
        return None