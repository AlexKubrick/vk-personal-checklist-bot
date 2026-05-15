from datetime import datetime

from app import db
from app.core.phrases import (
    EMPTY_CHECKLIST_TEXT,
    EMPTY_ALL_LIST_TEXT,
    ALL_LIST_HEADER_TEXT,
    MARK_DONE_HINT_TEXT,
    DELETE_HINT_TEXT,
    EMPTY_REMINDERS_TEXT,
    REMINDERS_HEADER_TEXT,
    UNREMIND_HINT_TEXT,
)
from app.core.weekdays import WEEKDAY_NAMES_RU, WEEKDAY_NAMES_RU_NOMINATIVE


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