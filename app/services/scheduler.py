import time

from app import db
from app.config import MORNING_CHECKLIST_TIME, EVENING_CHECKLIST_TIME
from app.core.phrases import (
    free_reminder_message_text,
    morning_checklist_title_text,
    evening_checklist_title_text,
    reminder_message_text,
)
from app.core.weekdays import WEEKDAY_NAMES_RU
from app.services.formatters import format_checklist, format_free_chores
from app.vk.keyboards import main_keyboard
from app.vk.senders import send_message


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