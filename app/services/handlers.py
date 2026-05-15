from datetime import datetime, timedelta

from app import db
from app.core.parsers import (
    parse_date,
    parse_time,
    looks_like_date,
    looks_like_time,
    parse_display_numbers,
)
from app.core.phrases import (
    ADD_EMPTY_TEXT,
    BUTTON_HELP,
    BUTTON_LIST,
    BUTTON_REMINDERS,
    BUTTON_TODAY,
    BUTTON_TOMORROW,
    CHECKLIST_FORMAT_TEXT,
    DELETE_FORMAT_TEXT,
    DELETE_MULTI_SUCCESS_TEXT,
    DELETE_NUMBER_NOT_FOUND_TEXT,
    DELETE_SUCCESS_TEXT,
    DONE_EMPTY_TEXT,
    DONE_FORMAT_TEXT,
    DONE_MULTI_SUCCESS_TEXT,
    DONE_REMAINING_TEXT,
    DONE_SUCCESS_TEXT,
    EMPTY_ALL_LIST_TEXT,
    EMPTY_CHECKLIST_TEXT,
    EMPTY_REMINDERS_TEXT,
    EMPTY_TASK_TITLE_TEXT,
    NOT_FOUND_NUMBER_TEXT,
    PAST_DATE_TEXT,
    REMIND_FORMAT_TEXT,
    UNKNOWN_COMMAND_TEXT,
    UNREMIND_FORMAT_TEXT,
    UNREMIND_MULTI_SUCCESS_TEXT,
    UNREMIND_NOT_FOUND_TEXT,
    UNREMIND_SUCCESS_TEXT,
    WELCOME_TEXT,
    WRONG_DAY_TEXT,
    checklist_enabled_text,
    free_added_text,
    free_reminder_enabled_text,
    help_text,
    once_added_text,
    once_added_with_time_text,
    reminder_enabled_text,
    today_title_text,
    tomorrow_title_text,
    weekly_added_text,
    weekly_added_with_time_text,
)
from app.core.weekdays import parse_weekday, try_parse_weekday, WEEKDAY_NAMES_RU
from app.services.formatters import (
    format_checklist,
    format_all_chores,
    format_reminders,
    get_all_reminders_for_user,
)
from app.vk.keyboards import main_keyboard
from app.vk.senders import send_message


def row_belongs_to_target_date(row, target_date) -> bool:
    if row["schedule_type"] == "free":
        return True

    if row["schedule_type"] == "weekly":
        return row["weekday"] == target_date.weekday()

    if row["schedule_type"] == "once":
        return row["scheduled_date"] == target_date.strftime("%Y-%m-%d")

    return False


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
    display_numbers = parse_display_numbers(parts)

    if not display_numbers:
        send_message(vk, peer_id, DONE_FORMAT_TEXT)
        return

    rows, target_date, list_type = get_rows_for_last_list(user_id)

    if not rows:
        send_message(
            vk,
            peer_id,
            EMPTY_CHECKLIST_TEXT,
            keyboard=main_keyboard()
        )
        return

    invalid_numbers = [
        number for number in display_numbers
        if number > len(rows)
    ]

    if invalid_numbers:
        send_message(vk, peer_id, NOT_FOUND_NUMBER_TEXT)
        return

    selected_rows = [
        rows[number - 1]
        for number in display_numbers
    ]

    wrong_day_rows = [
        row for row in selected_rows
        if not row_belongs_to_target_date(row, target_date)
    ]

    if wrong_day_rows:
        send_message(vk, peer_id, WRONG_DAY_TEXT)
        return

    chore_ids = [
        row["id"]
        for row in selected_rows
    ]

    done_count = 0

    for chore_id in chore_ids:
        result = db.mark_chore_done(
            user_id=user_id,
            chore_id=chore_id,
            target_date=target_date
        )

        if result == "ok":
            done_count += 1

    if done_count == 0:
        send_message(vk, peer_id, NOT_FOUND_NUMBER_TEXT)
        return

    if list_type == "all":
        updated_rows = db.get_all_active_chores(user_id)

        db.set_user_last_list(
            user_id=user_id,
            list_type="all",
            target_date=None
        )

        success_text = DONE_SUCCESS_TEXT if done_count == 1 else DONE_MULTI_SUCCESS_TEXT

        if updated_rows:
            text_message = f"{success_text}\n\n{format_all_chores(updated_rows)}"
        else:
            text_message = DONE_EMPTY_TEXT

        send_message(
            vk,
            peer_id,
            text_message,
            keyboard=main_keyboard()
        )
        return

    updated_rows = db.get_checklist_for_date(user_id, target_date)

    db.set_user_last_list(
        user_id=user_id,
        list_type=list_type,
        target_date=target_date
    )

    if not updated_rows:
        send_message(
            vk,
            peer_id,
            DONE_EMPTY_TEXT,
            keyboard=main_keyboard()
        )
        return

    title = (
        f"Оставшиеся дела на сегодня, {db.format_date_ru(target_date)}"
        if list_type == "today"
        else f"Оставшиеся дела на завтра, {db.format_date_ru(target_date)}"
    )

    success_text = DONE_REMAINING_TEXT if done_count == 1 else DONE_MULTI_SUCCESS_TEXT

    send_message(
        vk,
        peer_id,
        f"{success_text}\n\n{format_checklist(updated_rows, title)}",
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