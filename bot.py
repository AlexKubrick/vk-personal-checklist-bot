import os
import re
import time
import threading
from datetime import datetime, timedelta

from dotenv import load_dotenv
import vk_api
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType
from vk_api.keyboard import VkKeyboard, VkKeyboardColor
from vk_api.utils import get_random_id
from vk_api.exceptions import ApiError

import db


load_dotenv()

VK_GROUP_TOKEN = os.getenv("VK_GROUP_TOKEN")
VK_GROUP_ID = os.getenv("VK_GROUP_ID")

if not VK_GROUP_TOKEN:
    raise RuntimeError("Не найден VK_GROUP_TOKEN в .env")

if not VK_GROUP_ID:
    raise RuntimeError("Не найден VK_GROUP_ID в .env")


MORNING_CHECKLIST_TIME = "13:00"
EVENING_CHECKLIST_TIME = "23:00"


WELCOME_TEXT = (
    "Ах, вот и ты. Я уже начал опасаться, что мне придётся скучать в одиночестве.\n\n"
    "Я буду следить за твоими домашними делами, дорогуша. "
    "Кто-то же должен внести в этот хаос хоть каплю порядка."
)

HELP_INTRO_TEXT = "Вот чем мы будем усмирять этот домашний беспорядок:"
HELP_OUTRO_TEXT = "Пользуйся с достоинством. Или хотя бы делай вид."

UNKNOWN_COMMAND_TEXT = (
    "Я не понял эту команду.\n\n"
    "Какая загадочная, почти художественная попытка общения. "
    "Напиши /help, и мы притворимся, что ничего не случилось."
)

SYSTEM_ERROR_TEXT = (
    "Что-то пошло не так.\n\n"
    "Прекрасно. Просто прекрасно. Попробуй ещё раз или напиши /help."
)

EMPTY_TASK_TITLE_TEXT = (
    "Дело без названия?\n\n"
    "Смело. Бессмысленно, но смело. Напиши, что именно нужно сделать."
)

INVALID_DATE_TEXT = (
    "Дата выглядит сомнительно.\n\n"
    "Используй что-нибудь приличное: 13.05 или 13.05.2026."
)

INVALID_TIME_TEXT = (
    "Время указано странно.\n\n"
    "Попробуй 10:00, 0:55 или 0.55. Я верю в тебя. В разумных пределах."
)

PAST_DATE_TEXT = (
    "Это время уже в прошлом.\n\n"
    "Увы, даже я не настолько могущественен, чтобы вернуть его обратно."
)

UNKNOWN_WEEKDAY_TEXT = (
    "Я не узнал этот день недели.\n\n"
    "Попробуй пн, вт, ср, чт, пт, сб или вс. "
    "Краткость, как видишь, иногда спасает."
)

DONE_SUCCESS_TEXT = (
    "Готово. Дело отмечено.\n\n"
    "Смотри-ка, ты действительно справилась. Как восхитительно неожиданно."
)

DONE_REMAINING_TEXT = (
    "Одно дело повержено.\n\n"
    "Остальные пока ещё стоят. Самоуверенно. Непростительно."
)

DONE_EMPTY_TEXT = (
    "Все дела выполнены.\n\n"
    "Блистательно. Можешь позволить себе минуту самодовольства — я, пожалуй, тоже."
)

DELETE_SUCCESS_TEXT = (
    "Удалено.\n\n"
    "Я изящно вычеркнул это дело из твоей жизни. Почти терапевтично."
)

DELETE_MULTI_SUCCESS_TEXT = (
    "Удалено.\n\n"
    "Я изящно вычеркнул выбранные дела из твоей жизни. Почти терапевтично."
)

NOT_FOUND_NUMBER_TEXT = (
    "Такого номера я не нашёл.\n\n"
    "Либо дело сбежало, либо ты решила испытать моё терпение. "
    "Открой /today, /tomorrow или /list и попробуй снова."
)

DELETE_NUMBER_NOT_FOUND_TEXT = (
    "Такого номера в общем списке нет.\n\n"
    "Открой /list, прежде чем размахивать командами с такой уверенностью."
)

WRONG_DAY_TEXT = (
    "Это дело не принадлежит выбранному дню.\n\n"
    "Даже хаос, дорогуша, иногда придерживается расписания."
)

EMPTY_CHECKLIST_TEXT = (
    "Дел нет.\n\n"
    "Редкий, почти подозрительный момент покоя. "
    "Насладись им, пока судьба не вспомнила о тебе."
)

EMPTY_ALL_LIST_TEXT = (
    "Список пуст.\n\n"
    "Какое изысканное отсутствие ответственности. Я впечатлён."
)

ALL_LIST_HEADER_TEXT = (
    "Вот весь список активных дел.\n\n"
    "Маленькая коллекция обязанностей, надежд и отложенного раскаяния."
)

MARK_DONE_HINT_TEXT = "Отметить выполненным:\n/done номер"

DELETE_HINT_TEXT = (
    "Удалить дело или несколько дел:\n"
    "/delete номер\n"
    "/delete 1 3 5"
)

ADD_EMPTY_TEXT = (
    "Дело без названия?\n\n"
    "Смело. Бессмысленно, но смело. Напиши, что именно нужно сделать.\n\n"
    "Примеры:\n"
    "/add купить лампочки\n"
    "/add сб полить цветы\n"
    "/add 13.05 оплатить счёт"
)

CHECKLIST_FORMAT_TEXT = (
    "Чеклист без дня недели? Интригующе, но бесполезно.\n\n"
    "Формат:\n"
    "/checklist сб"
)

REMIND_FORMAT_TEXT = (
    "Напоминание требует хоть какого-то подобия структуры.\n\n"
    "Для дел по дням недели:\n"
    "/remind сб пт 19:00\n\n"
    "Для дел без даты:\n"
    "/remind free пн 10:00"
)

DONE_FORMAT_TEXT = (
    "Чтобы отметить дело, нужен номер.\n\n"
    "Формат:\n"
    "/done 1"
)

DELETE_FORMAT_TEXT = (
    "Чтобы удалить дело, нужен номер из общего списка.\n\n"
    "Формат:\n"
    "/delete 1\n"
    "/delete 1 3 5"
)

EMPTY_REMINDERS_TEXT = (
    "Активных напоминаний нет.\n\n"
    "Редкий случай, когда даже я ничего не контролирую. Насладись моментом."
)

REMINDERS_HEADER_TEXT = (
    "Вот твои активные напоминания.\n\n"
    "Маленькая коллекция будущих вторжений в твой покой."
)

UNREMIND_HINT_TEXT = (
    "Отключить напоминание или несколько:\n"
    "/unremind номер\n"
    "/unremind 1 2"
)

UNREMIND_FORMAT_TEXT = (
    "Чтобы отключить напоминание, нужен номер.\n\n"
    "Формат:\n"
    "/unremind 1\n"
    "/unremind 1 2\n\n"
    "Сначала открой /reminders, дорогуша. Так будет меньше хаоса."
)

UNREMIND_SUCCESS_TEXT = (
    "Готово. Напоминание отключено.\n\n"
    "Я перестану тревожить тебя именно по этому поводу. Какая редкая милость."
)

UNREMIND_MULTI_SUCCESS_TEXT = (
    "Готово. Напоминания отключены.\n\n"
    "Я перестану тревожить тебя по этим поводам. Какая редкая милость."
)

UNREMIND_NOT_FOUND_TEXT = (
    "Такого номера среди напоминаний нет.\n\n"
    "Открой /reminders и попробуй ещё раз. Желательно с точностью, а не вдохновением."
)

BUTTON_TODAY = "Сегодня"
BUTTON_TOMORROW = "Завтра"
BUTTON_LIST = "Список"
BUTTON_REMINDERS = "Напоминания"
BUTTON_HELP = "Помощь"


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


def weekly_added_text(title: str, weekday_name: str) -> str:
    return (
        f"Прекрасно. Я записал «{title}» на {weekday_name}.\n\n"
        "Теперь оно будет возвращаться каждую неделю. "
        "Уютная маленькая традиция. Или проклятие — тут как посмотреть."
    )


def weekly_added_with_time_text(title: str, weekday_name: str, task_time: str) -> str:
    return (
        "О, дело со временем. Смотри-ка, в этом хаосе появился намёк на порядок.\n\n"
        f"«{title}» добавлено на {weekday_name} в {task_time}. "
        "Постарайся не разочаровать нас обоих."
    )


def once_added_text(title: str, date_ru: str) -> str:
    return (
        f"Я записал «{title}» на {date_ru}.\n\n"
        "Одно маленькое дело. Один маленький шанс доказать, "
        "что порядок всё ещё возможен."
    )


def once_added_with_time_text(title: str, date_ru: str, task_time: str) -> str:
    return (
        "Как драматично точно.\n\n"
        f"«{title}» назначено на {date_ru} в {task_time}. "
        "Я буду наблюдать с неподдельным интересом."
    )


def free_added_text(title: str) -> str:
    return (
        f"Я записал «{title}» без даты.\n\n"
        "Свободное дело. Опасная форма хаоса — но теперь хотя бы под наблюдением."
    )


def checklist_enabled_text(weekday_name: str) -> str:
    return (
        f"Чеклист на {weekday_name} включён.\n\n"
        f"Утренний визит: {MORNING_CHECKLIST_TIME}\n"
        f"Вечерняя инспекция: {EVENING_CHECKLIST_TIME}\n\n"
        "Да, я буду появляться дважды. Постарайся не выглядеть слишком благодарной."
    )


def reminder_enabled_text(target_weekday: str, remind_weekday: str, remind_time: str) -> str:
    return (
        "Запомнил.\n\n"
        f"Каждую {remind_weekday} в {remind_time} "
        f"я буду напоминать тебе о делах на {target_weekday}.\n\n"
        "Как трогательно: я забочусь о твоём будущем больше, чем оно того заслуживает."
    )


def free_reminder_enabled_text(remind_weekday: str, remind_time: str) -> str:
    return (
        "Запомнил.\n\n"
        f"Каждую {remind_weekday} в {remind_time} "
        "я буду напоминать тебе о делах без даты.\n\n"
        "Они не привязаны к календарю, но, увы, всё ещё существуют."
    )


def today_title_text(date_ru: str) -> str:
    return (
        f"Вот твои дела на сегодня, {date_ru}.\n\n"
        "Выглядит терпимо. Даже, пожалуй, выполнимо."
    )


def tomorrow_title_text(date_ru: str) -> str:
    return (
        f"Вот дела на завтра, {date_ru}.\n\n"
        "Предусмотрительность тебе к лицу. Не привыкай, я не часто раздаю комплименты."
    )


def morning_checklist_title_text(date_ru: str) -> str:
    return (
        "Доброе утро, мой свет.\n\n"
        "Время встретиться с делами лицом к лицу. "
        "Ужасно, конечно, но кто-то должен быть храбрым.\n\n"
        f"Утренний чеклист на сегодня, {date_ru}"
    )


def evening_checklist_title_text(date_ru: str) -> str:
    return (
        "Вечерняя проверка, дорогуша.\n\n"
        "Посмотрим, с чем ты уже расправилась, "
        "а что всё ещё ждёт своей участи.\n\n"
        f"Вечерний чеклист на сегодня, {date_ru}"
    )


def reminder_message_text(target_weekday_name: str, date_ru: str, checklist_text: str) -> str:
    return (
        "Небольшое предупреждение, прежде чем завтрашний хаос распахнёт двери.\n\n"
        f"Скоро дела на {target_weekday_name}, {date_ru}:\n\n"
        f"{checklist_text}"
    )


def free_reminder_message_text(free_list_text: str) -> str:
    return (
        "Небольшое напоминание о делах без даты.\n\n"
        "Они не привязаны к календарю, но, увы, всё ещё существуют:\n\n"
        f"{free_list_text}\n\n"
        "Чтобы отметить выполненным, открой /list и используй /done номер."
    )


def help_text() -> str:
    return (
        f"{HELP_INTRO_TEXT}\n\n"

        "Добавить дело без даты:\n"
        "/add купить лампочки\n\n"

        "Добавить еженедельное дело:\n"
        "/add сб полить цветы\n"
        "/add сб 16:00 забрать заказ\n\n"

        "Добавить разовое дело:\n"
        "/add 13.05 помыть холодильник\n"
        "/add 13.05.2026 помыть холодильник\n"
        "/add 13.05 0:55 оплатить счёт\n\n"

        "Включить чеклист:\n"
        "/checklist сб\n\n"

        f"Чеклист приходит утром в {MORNING_CHECKLIST_TIME} "
        f"и вечером в {EVENING_CHECKLIST_TIME}.\n\n"

        "Напоминание о делах на день недели:\n"
        "/remind сб пт 19:00\n\n"

        "Напоминание о делах без даты:\n"
        "/remind free пн 10:00\n\n"

        "Посмотреть:\n"
        "/today\n"
        "/tomorrow\n"
        "/list\n"
        "/reminders\n\n"

        "Управление:\n"
        "/done номер\n"
        "/delete номер или номера\n"
        "/unremind номер или номера\n"
        "/help\n\n"

        f"{HELP_OUTRO_TEXT}"
    )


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


def main_keyboard():
    keyboard = VkKeyboard(one_time=False)

    keyboard.add_button(BUTTON_TODAY, color=VkKeyboardColor.POSITIVE)
    keyboard.add_button(BUTTON_TOMORROW, color=VkKeyboardColor.PRIMARY)

    keyboard.add_line()
    keyboard.add_button(BUTTON_LIST, color=VkKeyboardColor.SECONDARY)
    keyboard.add_button(BUTTON_REMINDERS, color=VkKeyboardColor.SECONDARY)

    keyboard.add_line()
    keyboard.add_button(BUTTON_HELP, color=VkKeyboardColor.SECONDARY)

    return keyboard.get_keyboard()


def send_message(vk, peer_id: int, text: str, keyboard=None):
    params = {
        "peer_id": peer_id,
        "message": text,
        "random_id": get_random_id(),
    }

    if keyboard:
        params["keyboard"] = keyboard

    try:
        vk.messages.send(**params)

    except ApiError as e:
        if getattr(e, "code", None) == 912 and keyboard:
            params.pop("keyboard", None)
            vk.messages.send(**params)
            return

        raise


def format_checklist(rows, title: str) -> str:
    if not rows:
        return EMPTY_CHECKLIST_TEXT

    lines = [f"{title} 🧹", ""]

    for index, row in enumerate(rows, start=1):
        status = "✅" if row["is_done"] else "⬜"

        if row["task_time"]:
            lines.append(f'{index}. {row["task_time"]} — {row["title"]} {status}')
        else:
            lines.append(f'{index}. {row["title"]} {status}')

    lines.append("")
    lines.append(MARK_DONE_HINT_TEXT)

    return "\n".join(lines)


def format_all_chores(rows) -> str:
    if not rows:
        return EMPTY_ALL_LIST_TEXT

    lines = [ALL_LIST_HEADER_TEXT, ""]

    for index, row in enumerate(rows, start=1):
        task_time = row["task_time"]

        if row["schedule_type"] == "free":
            lines.append(f'{index}. Без даты | {row["title"]}')

        elif row["schedule_type"] == "weekly":
            weekday_name = WEEKDAY_NAMES_RU_NOMINATIVE[row["weekday"]]

            if task_time:
                lines.append(f'{index}. Каждую {weekday_name} | {task_time} — {row["title"]}')
            else:
                lines.append(f'{index}. Каждую {weekday_name} | {row["title"]}')

        elif row["schedule_type"] == "once":
            date_ru = datetime.strptime(row["scheduled_date"], "%Y-%m-%d").strftime("%d.%m.%Y")

            if task_time:
                lines.append(f'{index}. {date_ru} | {task_time} — {row["title"]}')
            else:
                lines.append(f'{index}. {date_ru} | {row["title"]}')

    lines.append("")
    lines.append(DELETE_HINT_TEXT)
    lines.append("")
    lines.append(MARK_DONE_HINT_TEXT)

    return "\n".join(lines)


def format_free_chores(rows) -> str:
    if not rows:
        return EMPTY_ALL_LIST_TEXT

    lines = ["Дела без даты:", ""]

    for index, row in enumerate(rows, start=1):
        lines.append(f'{index}. {row["title"]}')

    return "\n".join(lines)


def get_all_reminders_for_user(user_id: int):
    weekly_reminders = db.get_all_active_reminders(user_id)
    free_reminders = db.get_all_active_free_reminders(user_id)

    result = []

    for row in weekly_reminders:
        result.append({
            "reminder_type": "weekly",
            "id": row["id"],
            "target_weekday": row["target_weekday"],
            "remind_weekday": row["remind_weekday"],
            "remind_time": row["remind_time"],
        })

    for row in free_reminders:
        result.append({
            "reminder_type": "free",
            "id": row["id"],
            "remind_weekday": row["remind_weekday"],
            "remind_time": row["remind_time"],
        })

    return result


def format_reminders(rows) -> str:
    if not rows:
        return EMPTY_REMINDERS_TEXT

    lines = [REMINDERS_HEADER_TEXT, ""]

    for index, row in enumerate(rows, start=1):
        remind_weekday = WEEKDAY_NAMES_RU_NOMINATIVE[row["remind_weekday"]]
        remind_time = row["remind_time"]

        if row["reminder_type"] == "weekly":
            target_weekday = WEEKDAY_NAMES_RU[row["target_weekday"]]
            lines.append(
                f"{index}. О делах на {target_weekday} | "
                f"каждую {remind_weekday} в {remind_time}"
            )

        elif row["reminder_type"] == "free":
            lines.append(
                f"{index}. О делах без даты | "
                f"каждую {remind_weekday} в {remind_time}"
            )

    lines.append("")
    lines.append(UNREMIND_HINT_TEXT)

    return "\n".join(lines)


def parse_display_numbers(parts):
    """
    Поддерживает:
    /delete 1
    /delete 1 3 5

    /unremind 1
    /unremind 1 2

    Возвращает список уникальных номеров.
    Если формат неправильный — возвращает None.
    """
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


def get_chore_id_from_rows_by_number(rows, display_number: int):
    if display_number < 1 or display_number > len(rows):
        return None

    return rows[display_number - 1]["id"]


def get_rows_for_last_list(user_id: int):
    last_list = db.get_user_last_list(user_id)

    if not last_list:
        target_date = db.now_dt().date()
        rows = db.get_checklist_for_date(user_id, target_date)
        return rows, target_date, "today"

    list_type = last_list["list_type"]

    if list_type == "today":
        target_date = db.now_dt().date()
        rows = db.get_checklist_for_date(user_id, target_date)
        return rows, target_date, "today"

    if list_type == "tomorrow":
        target_date = db.now_dt().date() + timedelta(days=1)
        rows = db.get_checklist_for_date(user_id, target_date)
        return rows, target_date, "tomorrow"

    if list_type == "all":
        rows = db.get_all_active_chores(user_id)
        target_date = db.now_dt().date()
        return rows, target_date, "all"

    target_date = db.now_dt().date()
    rows = db.get_checklist_for_date(user_id, target_date)
    return rows, target_date, "today"


def handle_add(vk, peer_id: int, user_id: int, text: str):
    raw = text.replace("/add", "", 1).strip()

    if not raw:
        send_message(vk, peer_id, ADD_EMPTY_TEXT)
        return

    parts = raw.split()
    first = parts[0]
    task_time = None
    title_parts = parts[1:]

    weekday = try_parse_weekday(first)

    if weekday is not None:
        if len(parts) < 2:
            send_message(vk, peer_id, EMPTY_TASK_TITLE_TEXT)
            return

        if len(parts) >= 3 and looks_like_time(parts[1]):
            try:
                task_time = parse_time(parts[1])
                title_parts = parts[2:]
            except ValueError as e:
                send_message(vk, peer_id, str(e))
                return

        title = " ".join(title_parts).strip()

        if not title:
            send_message(vk, peer_id, EMPTY_TASK_TITLE_TEXT)
            return

        db.add_weekly_chore(user_id, weekday, task_time, title)

        if task_time:
            msg = weekly_added_with_time_text(title, WEEKDAY_NAMES_RU[weekday], task_time)
        else:
            msg = weekly_added_text(title, WEEKDAY_NAMES_RU[weekday])

        send_message(vk, peer_id, msg)
        return

    if looks_like_date(first):
        if len(parts) < 2:
            send_message(vk, peer_id, EMPTY_TASK_TITLE_TEXT)
            return

        try:
            scheduled_date = parse_date(first)
            scheduled_date_db = scheduled_date.strftime("%Y-%m-%d")
        except ValueError as e:
            send_message(vk, peer_id, str(e))
            return

        if len(parts) >= 3 and looks_like_time(parts[1]):
            try:
                task_time = parse_time(parts[1])
                title_parts = parts[2:]
            except ValueError as e:
                send_message(vk, peer_id, str(e))
                return

        title = " ".join(title_parts).strip()

        if not title:
            send_message(vk, peer_id, EMPTY_TASK_TITLE_TEXT)
            return

        if task_time:
            scheduled_dt = datetime.strptime(
                f"{scheduled_date_db} {task_time}",
                "%Y-%m-%d %H:%M"
            )
            current_dt = db.now_dt().replace(tzinfo=None)

            if scheduled_dt <= current_dt:
                send_message(vk, peer_id, PAST_DATE_TEXT)
                return
        else:
            if scheduled_date < db.now_dt().date():
                send_message(vk, peer_id, PAST_DATE_TEXT)
                return

        db.add_once_chore(user_id, scheduled_date_db, task_time, title)

        date_ru = scheduled_date.strftime("%d.%m.%Y")

        if task_time:
            msg = once_added_with_time_text(title, date_ru, task_time)
        else:
            msg = once_added_text(title, date_ru)

        send_message(vk, peer_id, msg)
        return

    title = raw.strip()

    if not title:
        send_message(vk, peer_id, EMPTY_TASK_TITLE_TEXT)
        return

    db.add_free_chore(user_id, title)
    send_message(vk, peer_id, free_added_text(title))


def handle_checklist(vk, peer_id: int, user_id: int, text: str):
    raw = text.replace("/checklist", "", 1).strip()
    parts = raw.split()

    if len(parts) != 1:
        send_message(vk, peer_id, CHECKLIST_FORMAT_TEXT)
        return

    try:
        weekday = parse_weekday(parts[0])
    except ValueError as e:
        send_message(vk, peer_id, str(e))
        return

    db.enable_checklist_weekday(user_id, weekday)
    send_message(vk, peer_id, checklist_enabled_text(WEEKDAY_NAMES_RU[weekday]))


def handle_remind(vk, peer_id: int, user_id: int, text: str):
    raw = text.replace("/remind", "", 1).strip()
    parts = raw.split()

    if not parts:
        send_message(vk, peer_id, REMIND_FORMAT_TEXT)
        return

    if parts[0].lower() == "free":
        if len(parts) != 3:
            send_message(vk, peer_id, REMIND_FORMAT_TEXT)
            return

        try:
            remind_weekday = parse_weekday(parts[1])
            remind_time = parse_time(parts[2])
        except ValueError as e:
            send_message(vk, peer_id, str(e))
            return

        db.add_free_reminder_rule(user_id, remind_weekday, remind_time)

        send_message(
            vk,
            peer_id,
            free_reminder_enabled_text(WEEKDAY_NAMES_RU[remind_weekday], remind_time)
        )
        return

    if len(parts) != 3:
        send_message(vk, peer_id, REMIND_FORMAT_TEXT)
        return

    try:
        target_weekday = parse_weekday(parts[0])
        remind_weekday = parse_weekday(parts[1])
        remind_time = parse_time(parts[2])
    except ValueError as e:
        send_message(vk, peer_id, str(e))
        return

    db.add_weekly_reminder_rule(
        user_id=user_id,
        target_weekday=target_weekday,
        remind_weekday=remind_weekday,
        remind_time=remind_time
    )

    send_message(
        vk,
        peer_id,
        reminder_enabled_text(
            WEEKDAY_NAMES_RU[target_weekday],
            WEEKDAY_NAMES_RU[remind_weekday],
            remind_time
        )
    )


def handle_today(vk, peer_id: int, user_id: int):
    target_date = db.now_dt().date()
    rows = db.get_checklist_for_date(user_id, target_date)

    db.set_user_last_list(user_id, "today", target_date)

    send_message(
        vk,
        peer_id,
        format_checklist(rows, today_title_text(db.format_date_ru(target_date))),
        keyboard=main_keyboard()
    )


def handle_tomorrow(vk, peer_id: int, user_id: int):
    target_date = db.now_dt().date() + timedelta(days=1)
    rows = db.get_checklist_for_date(user_id, target_date)

    db.set_user_last_list(user_id, "tomorrow", target_date)

    send_message(
        vk,
        peer_id,
        format_checklist(rows, tomorrow_title_text(db.format_date_ru(target_date))),
        keyboard=main_keyboard()
    )


def handle_list(vk, peer_id: int, user_id: int):
    rows = db.get_all_active_chores(user_id)

    db.set_user_last_list(user_id, "all", None)

    send_message(
        vk,
        peer_id,
        format_all_chores(rows),
        keyboard=main_keyboard()
    )


def handle_reminders(vk, peer_id: int, user_id: int):
    rows = get_all_reminders_for_user(user_id)

    send_message(
        vk,
        peer_id,
        format_reminders(rows),
        keyboard=main_keyboard()
    )


def handle_unremind(vk, peer_id: int, user_id: int, text: str):
    parts = text.split()
    display_numbers = parse_display_numbers(parts)

    if not display_numbers:
        send_message(
            vk,
            peer_id,
            UNREMIND_FORMAT_TEXT,
            keyboard=main_keyboard()
        )
        return

    rows = get_all_reminders_for_user(user_id)

    if not rows:
        send_message(
            vk,
            peer_id,
            EMPTY_REMINDERS_TEXT,
            keyboard=main_keyboard()
        )
        return

    invalid_numbers = [
        number for number in display_numbers
        if number > len(rows)
    ]

    if invalid_numbers:
        send_message(
            vk,
            peer_id,
            UNREMIND_NOT_FOUND_TEXT,
            keyboard=main_keyboard()
        )
        return

    selected_reminders = [
        rows[number - 1]
        for number in display_numbers
    ]

    disabled_count = 0

    for selected in selected_reminders:
        if selected["reminder_type"] == "weekly":
            ok = db.disable_weekly_reminder(
                user_id=user_id,
                reminder_id=selected["id"]
            )
        else:
            ok = db.disable_free_reminder(
                user_id=user_id,
                reminder_id=selected["id"]
            )

        if ok:
            disabled_count += 1

    if disabled_count == 0:
        send_message(
            vk,
            peer_id,
            UNREMIND_NOT_FOUND_TEXT,
            keyboard=main_keyboard()
        )
        return

    updated_rows = get_all_reminders_for_user(user_id)

    if disabled_count == 1:
        success_text = UNREMIND_SUCCESS_TEXT
    else:
        success_text = UNREMIND_MULTI_SUCCESS_TEXT

    send_message(
        vk,
        peer_id,
        f"{success_text}\n\n{format_reminders(updated_rows)}",
        keyboard=main_keyboard()
    )


def handle_done(vk, peer_id: int, user_id: int, text: str):
    parts = text.split()

    if len(parts) != 2 or not parts[1].isdigit():
        send_message(vk, peer_id, DONE_FORMAT_TEXT)
        return

    display_number = int(parts[1])

    rows, target_date, list_type = get_rows_for_last_list(user_id)
    chore_id = get_chore_id_from_rows_by_number(rows, display_number)

    if chore_id is None:
        send_message(vk, peer_id, NOT_FOUND_NUMBER_TEXT)
        return

    result = db.mark_chore_done(user_id, chore_id, target_date)

    if result == "not_found":
        send_message(vk, peer_id, NOT_FOUND_NUMBER_TEXT)
        return

    if result == "wrong_day":
        send_message(vk, peer_id, WRONG_DAY_TEXT)
        return

    if list_type == "all":
        updated_rows = db.get_all_active_chores(user_id)
        db.set_user_last_list(user_id, "all", None)

        if updated_rows:
            text_message = f"{DONE_SUCCESS_TEXT}\n\n{format_all_chores(updated_rows)}"
        else:
            text_message = DONE_EMPTY_TEXT

        send_message(vk, peer_id, text_message, keyboard=main_keyboard())
        return

    updated_rows = db.get_checklist_for_date(user_id, target_date)
    db.set_user_last_list(user_id, list_type, target_date)

    if not updated_rows:
        send_message(vk, peer_id, DONE_EMPTY_TEXT, keyboard=main_keyboard())
        return

    title = (
        f"Оставшиеся дела на сегодня, {db.format_date_ru(target_date)}"
        if list_type == "today"
        else f"Оставшиеся дела на завтра, {db.format_date_ru(target_date)}"
    )

    send_message(
        vk,
        peer_id,
        f"{DONE_REMAINING_TEXT}\n\n{format_checklist(updated_rows, title)}",
        keyboard=main_keyboard()
    )


def handle_delete(vk, peer_id: int, user_id: int, text: str):
    parts = text.split()
    display_numbers = parse_display_numbers(parts)

    if not display_numbers:
        send_message(vk, peer_id, DELETE_FORMAT_TEXT)
        return

    rows = db.get_all_active_chores(user_id)

    if not rows:
        send_message(
            vk,
            peer_id,
            EMPTY_ALL_LIST_TEXT,
            keyboard=main_keyboard()
        )
        return

    invalid_numbers = [
        number for number in display_numbers
        if number > len(rows)
    ]

    if invalid_numbers:
        send_message(
            vk,
            peer_id,
            DELETE_NUMBER_NOT_FOUND_TEXT,
            keyboard=main_keyboard()
        )
        return

    chore_ids = [
        rows[number - 1]["id"]
        for number in display_numbers
    ]

    deleted_count = 0

    for chore_id in chore_ids:
        ok = db.delete_chore(
            user_id=user_id,
            chore_id=chore_id
        )

        if ok:
            deleted_count += 1

    updated_rows = db.get_all_active_chores(user_id)

    db.set_user_last_list(
        user_id=user_id,
        list_type="all",
        target_date=None
    )

    if deleted_count == 0:
        send_message(
            vk,
            peer_id,
            DELETE_NUMBER_NOT_FOUND_TEXT,
            keyboard=main_keyboard()
        )
        return

    if deleted_count == 1:
        success_text = DELETE_SUCCESS_TEXT
    else:
        success_text = DELETE_MULTI_SUCCESS_TEXT

    if updated_rows:
        text_message = f"{success_text}\n\n{format_all_chores(updated_rows)}"
    else:
        text_message = f"{success_text}\n\n{EMPTY_ALL_LIST_TEXT}"

    send_message(
        vk,
        peer_id,
        text_message,
        keyboard=main_keyboard()
    )


def handle_message(vk, peer_id: int, user_id: int, text: str):
    text = text.strip()

    if not text:
        return

    lower_text = text.lower()

    if lower_text == "/start":
        send_message(
            vk,
            peer_id,
            f"{WELCOME_TEXT}\n\n{help_text()}",
            keyboard=main_keyboard()
        )
        return

    if lower_text in ["/help", "помощь", BUTTON_HELP.lower()]:
        send_message(vk, peer_id, help_text(), keyboard=main_keyboard())
        return

    if lower_text in [BUTTON_TODAY.lower(), "/today"]:
        handle_today(vk, peer_id, user_id)
        return

    if lower_text in [BUTTON_TOMORROW.lower(), "/tomorrow"]:
        handle_tomorrow(vk, peer_id, user_id)
        return

    if lower_text in [BUTTON_LIST.lower(), "/list"]:
        handle_list(vk, peer_id, user_id)
        return

    if lower_text in [BUTTON_REMINDERS.lower(), "/reminders"]:
        handle_reminders(vk, peer_id, user_id)
        return

    if lower_text.startswith("/add"):
        handle_add(vk, peer_id, user_id, text)
        return

    if lower_text.startswith("/checklist"):
        handle_checklist(vk, peer_id, user_id, text)
        return

    if lower_text.startswith("/setchecklist"):
        text = text.replace("/setchecklist", "/checklist", 1)
        handle_checklist(vk, peer_id, user_id, text)
        return

    if lower_text.startswith("/unremind"):
        handle_unremind(vk, peer_id, user_id, text)
        return

    if lower_text.startswith("/remind"):
        handle_remind(vk, peer_id, user_id, text)
        return

    if lower_text.startswith("/done"):
        handle_done(vk, peer_id, user_id, text)
        return

    if lower_text.startswith("/delete"):
        handle_delete(vk, peer_id, user_id, text)
        return

    send_message(vk, peer_id, UNKNOWN_COMMAND_TEXT, keyboard=main_keyboard())


def checklist_loop(vk):
    while True:
        try:
            current = db.now_dt()
            current_date = current.date()
            current_time = current.strftime("%H:%M")
            current_weekday = current.weekday()

            checklist_configs = []

            if current_time == MORNING_CHECKLIST_TIME:
                checklist_configs.append(("morning", morning_checklist_title_text))

            if current_time == EVENING_CHECKLIST_TIME:
                checklist_configs.append(("evening", evening_checklist_title_text))

            for checklist_type, title_builder in checklist_configs:
                users = db.get_users_for_checklist_weekday(current_weekday)

                for user in users:
                    user_id = user["user_id"]

                    if db.was_daily_checklist_sent(user_id, current_date, checklist_type):
                        continue

                    rows = db.get_checklist_for_date(user_id, current_date)

                    if rows:
                        db.set_user_last_list(user_id, "today", current_date)

                        title = title_builder(db.format_date_ru(current_date))

                        send_message(
                            vk,
                            user_id,
                            format_checklist(rows, title),
                            keyboard=main_keyboard()
                        )

                    db.mark_daily_checklist_sent(user_id, current_date, checklist_type)

        except Exception as e:
            print("Ошибка в checklist_loop:", e)

        time.sleep(60)


def reminder_rules_loop(vk):
    while True:
        try:
            current = db.now_dt()
            current_date = current.date()
            current_weekday = current.weekday()
            current_time = current.strftime("%H:%M")
            remind_date_str = db.date_to_str(current_date)

            rules = db.get_due_reminder_rules(current_weekday, current_time)

            for rule in rules:
                rule_id = rule["id"]
                user_id = rule["user_id"]
                target_weekday = rule["target_weekday"]

                if db.was_reminder_sent(user_id, rule_id, remind_date_str):
                    continue

                target_date = db.get_next_date_for_weekday(
                    from_date=current_date,
                    target_weekday=target_weekday,
                    include_today=True
                )

                rows = db.get_checklist_for_date(user_id, target_date)

                if rows:
                    target_weekday_name = WEEKDAY_NAMES_RU[target_weekday]
                    checklist_text = format_checklist(rows, "Предстоящий чеклист")

                    text_message = reminder_message_text(
                        target_weekday_name=target_weekday_name,
                        date_ru=db.format_date_ru(target_date),
                        checklist_text=checklist_text
                    )

                    send_message(vk, user_id, text_message, keyboard=main_keyboard())

                db.mark_reminder_sent(user_id, rule_id, remind_date_str)

        except Exception as e:
            print("Ошибка в reminder_rules_loop:", e)

        time.sleep(60)


def free_reminder_loop(vk):
    while True:
        try:
            current = db.now_dt()
            current_date_str = db.date_to_str(current.date())
            current_weekday = current.weekday()
            current_time = current.strftime("%H:%M")

            rules = db.get_due_free_reminder_rules(current_weekday, current_time)

            for rule in rules:
                rule_id = rule["id"]
                user_id = rule["user_id"]

                if db.was_free_reminder_sent(user_id, rule_id, current_date_str):
                    continue

                rows = db.get_active_free_chores(user_id)

                if rows:
                    free_list_text = format_free_chores(rows)

                    send_message(
                        vk,
                        user_id,
                        free_reminder_message_text(free_list_text),
                        keyboard=main_keyboard()
                    )

                db.mark_free_reminder_sent(user_id, rule_id, current_date_str)

        except Exception as e:
            print("Ошибка в free_reminder_loop:", e)

        time.sleep(60)


def main():
    db.init_db()

    vk_session = vk_api.VkApi(token=VK_GROUP_TOKEN)
    vk = vk_session.get_api()

    longpoll = VkBotLongPoll(vk_session, int(VK_GROUP_ID))

    threading.Thread(target=checklist_loop, args=(vk,), daemon=True).start()
    threading.Thread(target=reminder_rules_loop, args=(vk,), daemon=True).start()
    threading.Thread(target=free_reminder_loop, args=(vk,), daemon=True).start()

    print("Бот запущен. База: PostgreSQL. Часовой пояс: Asia/Novosibirsk")

    for event in longpoll.listen():
        if event.type != VkBotEventType.MESSAGE_NEW:
            continue

        message = event.object.message

        text = message.get("text", "")
        peer_id = message.get("peer_id")
        user_id = message.get("from_id")

        if not peer_id or not user_id:
            continue

        try:
            handle_message(vk, peer_id, user_id, text)
        except Exception as e:
            print("Ошибка обработки сообщения:", e)

            try:
                send_message(
                    vk,
                    peer_id,
                    SYSTEM_ERROR_TEXT,
                    keyboard=main_keyboard()
                )
            except Exception as send_error:
                print("Не удалось отправить сообщение об ошибке:", send_error)


if __name__ == "__main__":
    main()