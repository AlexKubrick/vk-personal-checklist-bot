import os
from datetime import datetime, date, timedelta
from typing import Optional

from dotenv import load_dotenv
from zoneinfo import ZoneInfo
import psycopg
from psycopg.rows import dict_row


load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("Не найден DATABASE_URL в .env")

TIMEZONE = ZoneInfo("Asia/Novosibirsk")


def get_connection():
    return psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row
    )


def now_dt() -> datetime:
    return datetime.now(TIMEZONE)


def now_naive() -> datetime:
    return now_dt().replace(tzinfo=None)


def date_to_str(value: date) -> str:
    return value.strftime("%Y-%m-%d")


def format_date_ru(value: date) -> str:
    return value.strftime("%d.%m.%Y")


def init_db():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS chores (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    title TEXT NOT NULL,

                    schedule_type TEXT NOT NULL,

                    weekday INTEGER,
                    scheduled_date DATE,
                    task_time TIME,

                    is_active BOOLEAN NOT NULL DEFAULT TRUE,
                    created_at TIMESTAMP NOT NULL
                );
            """)

            # Миграция: разрешаем типы weekly, once, free.
            # Если раньше CHECK разрешал только weekly/once, он будет заменён.
            cur.execute("""
                DO $$
                DECLARE
                    r RECORD;
                BEGIN
                    FOR r IN
                        SELECT conname
                        FROM pg_constraint
                        WHERE conrelid = 'chores'::regclass
                          AND contype = 'c'
                          AND pg_get_constraintdef(oid) ILIKE '%schedule_type%'
                    LOOP
                        EXECUTE format('ALTER TABLE chores DROP CONSTRAINT IF EXISTS %I', r.conname);
                    END LOOP;
                END $$;
            """)

            cur.execute("""
                ALTER TABLE chores
                ADD CONSTRAINT chores_schedule_type_check
                CHECK (schedule_type IN ('weekly', 'once', 'free'));
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS chore_completions (
                    id SERIAL PRIMARY KEY,
                    chore_id INTEGER NOT NULL REFERENCES chores(id) ON DELETE CASCADE,
                    user_id BIGINT NOT NULL,
                    date DATE NOT NULL,
                    completed_at TIMESTAMP NOT NULL,

                    UNIQUE(chore_id, user_id, date)
                );
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS checklist_weekdays (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    weekday INTEGER NOT NULL,
                    is_active BOOLEAN NOT NULL DEFAULT TRUE,
                    created_at TIMESTAMP NOT NULL,

                    UNIQUE(user_id, weekday)
                );
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS daily_checklist_sends (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    checklist_date DATE NOT NULL,
                    checklist_type TEXT NOT NULL CHECK (checklist_type IN ('morning', 'evening')),
                    sent_at TIMESTAMP NOT NULL,

                    UNIQUE(user_id, checklist_date, checklist_type)
                );
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS reminder_rules (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,

                    target_weekday INTEGER NOT NULL,
                    remind_weekday INTEGER NOT NULL,
                    remind_time TIME NOT NULL,

                    is_active BOOLEAN NOT NULL DEFAULT TRUE,
                    created_at TIMESTAMP NOT NULL
                );
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS reminder_sends (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    reminder_rule_id INTEGER NOT NULL REFERENCES reminder_rules(id) ON DELETE CASCADE,
                    remind_date DATE NOT NULL,
                    sent_at TIMESTAMP NOT NULL,

                    UNIQUE(user_id, reminder_rule_id, remind_date)
                );
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS free_reminder_rules (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    remind_weekday INTEGER NOT NULL,
                    remind_time TIME NOT NULL,
                    is_active BOOLEAN NOT NULL DEFAULT TRUE,
                    created_at TIMESTAMP NOT NULL
                );
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS free_reminder_sends (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    free_reminder_rule_id INTEGER NOT NULL REFERENCES free_reminder_rules(id) ON DELETE CASCADE,
                    remind_date DATE NOT NULL,
                    sent_at TIMESTAMP NOT NULL,

                    UNIQUE(user_id, free_reminder_rule_id, remind_date)
                );
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS user_last_lists (
                    user_id BIGINT PRIMARY KEY,
                    list_type TEXT NOT NULL CHECK (list_type IN ('today', 'tomorrow', 'all')),
                    target_date DATE,
                    updated_at TIMESTAMP NOT NULL
                );
            """)

            conn.commit()


def normalize_row(row):
    if not row:
        return row

    row = dict(row)

    if row.get("task_time") is not None:
        row["task_time"] = row["task_time"].strftime("%H:%M")

    if row.get("scheduled_date") is not None:
        row["scheduled_date"] = row["scheduled_date"].strftime("%Y-%m-%d")

    if row.get("remind_time") is not None:
        row["remind_time"] = row["remind_time"].strftime("%H:%M")

    if row.get("target_date") is not None:
        row["target_date"] = row["target_date"].strftime("%Y-%m-%d")

    return row


def normalize_rows(rows):
    return [normalize_row(row) for row in rows]


def add_weekly_chore(user_id: int, weekday: int, task_time: Optional[str], title: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO chores (
                    user_id,
                    title,
                    schedule_type,
                    weekday,
                    scheduled_date,
                    task_time,
                    is_active,
                    created_at
                )
                VALUES (%s, %s, 'weekly', %s, NULL, %s, TRUE, %s)
            """, (
                user_id,
                title,
                weekday,
                task_time,
                now_naive()
            ))

            conn.commit()


def add_once_chore(user_id: int, scheduled_date: str, task_time: Optional[str], title: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO chores (
                    user_id,
                    title,
                    schedule_type,
                    weekday,
                    scheduled_date,
                    task_time,
                    is_active,
                    created_at
                )
                VALUES (%s, %s, 'once', NULL, %s, %s, TRUE, %s)
            """, (
                user_id,
                title,
                scheduled_date,
                task_time,
                now_naive()
            ))

            conn.commit()


def add_free_chore(user_id: int, title: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO chores (
                    user_id,
                    title,
                    schedule_type,
                    weekday,
                    scheduled_date,
                    task_time,
                    is_active,
                    created_at
                )
                VALUES (%s, %s, 'free', NULL, NULL, NULL, TRUE, %s)
            """, (
                user_id,
                title,
                now_naive()
            ))

            conn.commit()


def delete_chore(user_id: int, chore_id: int) -> bool:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE chores
                SET is_active = FALSE
                WHERE id = %s
                  AND user_id = %s
                  AND is_active = TRUE
            """, (
                chore_id,
                user_id
            ))

            changed = cur.rowcount
            conn.commit()

            return changed > 0


def chore_belongs_to_date(chore, target_date: date) -> bool:
    if chore["schedule_type"] == "free":
        return True

    if chore["schedule_type"] == "weekly":
        return chore["weekday"] == target_date.weekday()

    if chore["schedule_type"] == "once":
        return chore["scheduled_date"] == target_date

    return False


def mark_chore_done(user_id: int, chore_id: int, target_date: date) -> str:
    """
    ok — успешно
    not_found — дело не найдено
    wrong_day — дело есть, но оно не на выбранную дату

    weekly остаётся активным после /done.
    once и free после /done становятся неактивными.
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    id,
                    user_id,
                    schedule_type,
                    weekday,
                    scheduled_date
                FROM chores
                WHERE id = %s
                  AND user_id = %s
                  AND is_active = TRUE
            """, (
                chore_id,
                user_id
            ))

            chore = cur.fetchone()

            if not chore:
                return "not_found"

            if not chore_belongs_to_date(chore, target_date):
                return "wrong_day"

            cur.execute("""
                INSERT INTO chore_completions (
                    chore_id,
                    user_id,
                    date,
                    completed_at
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (chore_id, user_id, date) DO NOTHING
            """, (
                chore_id,
                user_id,
                target_date,
                now_naive()
            ))

            if chore["schedule_type"] in ("once", "free"):
                cur.execute("""
                    UPDATE chores
                    SET is_active = FALSE
                    WHERE id = %s
                      AND user_id = %s
                """, (
                    chore_id,
                    user_id
                ))

            conn.commit()

    return "ok"


def get_checklist_for_date(user_id: int, target_date: date):
    weekday = target_date.weekday()

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    c.id,
                    c.title,
                    c.schedule_type,
                    c.weekday,
                    c.scheduled_date,
                    c.task_time,
                    CASE
                        WHEN cc.id IS NULL THEN 0
                        ELSE 1
                    END AS is_done
                FROM chores c
                LEFT JOIN chore_completions cc
                    ON cc.chore_id = c.id
                    AND cc.user_id = c.user_id
                    AND cc.date = %s
                WHERE c.user_id = %s
                  AND c.is_active = TRUE
                  AND (
                        (c.schedule_type = 'weekly' AND c.weekday = %s)
                        OR
                        (c.schedule_type = 'once' AND c.scheduled_date = %s)
                  )
                ORDER BY
                    CASE WHEN c.task_time IS NULL THEN 1 ELSE 0 END,
                    c.task_time,
                    c.id
            """, (
                target_date,
                user_id,
                weekday,
                target_date
            ))

            rows = cur.fetchall()

    return normalize_rows(rows)


def get_all_active_chores(user_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    id,
                    title,
                    schedule_type,
                    weekday,
                    scheduled_date,
                    task_time
                FROM chores
                WHERE user_id = %s
                  AND is_active = TRUE
                ORDER BY
                    CASE schedule_type
                        WHEN 'free' THEN 0
                        WHEN 'weekly' THEN 1
                        WHEN 'once' THEN 2
                        ELSE 3
                    END,
                    scheduled_date,
                    weekday,
                    CASE WHEN task_time IS NULL THEN 1 ELSE 0 END,
                    task_time,
                    id
            """, (
                user_id,
            ))

            rows = cur.fetchall()

    return normalize_rows(rows)


def get_active_free_chores(user_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    id,
                    title,
                    schedule_type,
                    weekday,
                    scheduled_date,
                    task_time
                FROM chores
                WHERE user_id = %s
                  AND is_active = TRUE
                  AND schedule_type = 'free'
                ORDER BY id
            """, (
                user_id,
            ))

            rows = cur.fetchall()

    return normalize_rows(rows)


def enable_checklist_weekday(user_id: int, weekday: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO checklist_weekdays (
                    user_id,
                    weekday,
                    is_active,
                    created_at
                )
                VALUES (%s, %s, TRUE, %s)
                ON CONFLICT (user_id, weekday)
                DO UPDATE SET
                    is_active = TRUE
            """, (
                user_id,
                weekday,
                now_naive()
            ))

            conn.commit()


def get_users_for_checklist_weekday(weekday: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT user_id, weekday
                FROM checklist_weekdays
                WHERE weekday = %s
                  AND is_active = TRUE
            """, (
                weekday,
            ))

            rows = cur.fetchall()

    return normalize_rows(rows)


def was_daily_checklist_sent(user_id: int, checklist_date: date, checklist_type: str) -> bool:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id
                FROM daily_checklist_sends
                WHERE user_id = %s
                  AND checklist_date = %s
                  AND checklist_type = %s
            """, (
                user_id,
                checklist_date,
                checklist_type
            ))

            row = cur.fetchone()

    return row is not None


def mark_daily_checklist_sent(user_id: int, checklist_date: date, checklist_type: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO daily_checklist_sends (
                    user_id,
                    checklist_date,
                    checklist_type,
                    sent_at
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (user_id, checklist_date, checklist_type) DO NOTHING
            """, (
                user_id,
                checklist_date,
                checklist_type,
                now_naive()
            ))

            conn.commit()


def add_weekly_reminder_rule(
    user_id: int,
    target_weekday: int,
    remind_weekday: int,
    remind_time: str
):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO reminder_rules (
                    user_id,
                    target_weekday,
                    remind_weekday,
                    remind_time,
                    is_active,
                    created_at
                )
                VALUES (%s, %s, %s, %s, TRUE, %s)
            """, (
                user_id,
                target_weekday,
                remind_weekday,
                remind_time,
                now_naive()
            ))

            conn.commit()


def get_due_reminder_rules(current_weekday: int, current_time: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    id,
                    user_id,
                    target_weekday,
                    remind_weekday,
                    remind_time
                FROM reminder_rules
                WHERE is_active = TRUE
                  AND remind_weekday = %s
                  AND remind_time = %s
            """, (
                current_weekday,
                current_time
            ))

            rows = cur.fetchall()

    return normalize_rows(rows)


def was_reminder_sent(user_id: int, rule_id: int, remind_date: str) -> bool:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id
                FROM reminder_sends
                WHERE user_id = %s
                  AND reminder_rule_id = %s
                  AND remind_date = %s
            """, (
                user_id,
                rule_id,
                remind_date
            ))

            row = cur.fetchone()

    return row is not None


def mark_reminder_sent(user_id: int, rule_id: int, remind_date: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO reminder_sends (
                    user_id,
                    reminder_rule_id,
                    remind_date,
                    sent_at
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (user_id, reminder_rule_id, remind_date) DO NOTHING
            """, (
                user_id,
                rule_id,
                remind_date,
                now_naive()
            ))

            conn.commit()


def add_free_reminder_rule(user_id: int, remind_weekday: int, remind_time: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO free_reminder_rules (
                    user_id,
                    remind_weekday,
                    remind_time,
                    is_active,
                    created_at
                )
                VALUES (%s, %s, %s, TRUE, %s)
            """, (
                user_id,
                remind_weekday,
                remind_time,
                now_naive()
            ))

            conn.commit()


def get_due_free_reminder_rules(current_weekday: int, current_time: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    id,
                    user_id,
                    remind_weekday,
                    remind_time
                FROM free_reminder_rules
                WHERE is_active = TRUE
                  AND remind_weekday = %s
                  AND remind_time = %s
            """, (
                current_weekday,
                current_time
            ))

            rows = cur.fetchall()

    return normalize_rows(rows)


def was_free_reminder_sent(user_id: int, rule_id: int, remind_date: str) -> bool:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id
                FROM free_reminder_sends
                WHERE user_id = %s
                  AND free_reminder_rule_id = %s
                  AND remind_date = %s
            """, (
                user_id,
                rule_id,
                remind_date
            ))

            row = cur.fetchone()

    return row is not None


def mark_free_reminder_sent(user_id: int, rule_id: int, remind_date: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO free_reminder_sends (
                    user_id,
                    free_reminder_rule_id,
                    remind_date,
                    sent_at
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (user_id, free_reminder_rule_id, remind_date) DO NOTHING
            """, (
                user_id,
                rule_id,
                remind_date,
                now_naive()
            ))

            conn.commit()


def get_all_active_reminders(user_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    id,
                    user_id,
                    target_weekday,
                    remind_weekday,
                    remind_time,
                    'weekly' AS reminder_type
                FROM reminder_rules
                WHERE user_id = %s
                  AND is_active = TRUE
                ORDER BY remind_weekday, remind_time, id
            """, (
                user_id,
            ))

            rows = cur.fetchall()

    return normalize_rows(rows)


def get_all_active_free_reminders(user_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    id,
                    user_id,
                    remind_weekday,
                    remind_time,
                    'free' AS reminder_type
                FROM free_reminder_rules
                WHERE user_id = %s
                  AND is_active = TRUE
                ORDER BY remind_weekday, remind_time, id
            """, (
                user_id,
            ))

            rows = cur.fetchall()

    return normalize_rows(rows)


def disable_weekly_reminder(user_id: int, reminder_id: int) -> bool:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE reminder_rules
                SET is_active = FALSE
                WHERE id = %s
                  AND user_id = %s
                  AND is_active = TRUE
            """, (
                reminder_id,
                user_id
            ))

            changed = cur.rowcount
            conn.commit()

            return changed > 0


def disable_free_reminder(user_id: int, reminder_id: int) -> bool:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE free_reminder_rules
                SET is_active = FALSE
                WHERE id = %s
                  AND user_id = %s
                  AND is_active = TRUE
            """, (
                reminder_id,
                user_id
            ))

            changed = cur.rowcount
            conn.commit()

            return changed > 0


def get_next_date_for_weekday(
    from_date: date,
    target_weekday: int,
    include_today: bool = False
) -> date:
    """
    Если include_today=True и target_weekday совпадает с сегодняшним днём,
    возвращаем from_date, а не дату через неделю.
    """
    days_ahead = target_weekday - from_date.weekday()

    if days_ahead < 0:
        days_ahead += 7

    if days_ahead == 0 and not include_today:
        days_ahead = 7

    return from_date + timedelta(days=days_ahead)


def set_user_last_list(user_id: int, list_type: str, target_date: Optional[date]):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO user_last_lists (
                    user_id,
                    list_type,
                    target_date,
                    updated_at
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (user_id)
                DO UPDATE SET
                    list_type = EXCLUDED.list_type,
                    target_date = EXCLUDED.target_date,
                    updated_at = EXCLUDED.updated_at
            """, (
                user_id,
                list_type,
                target_date,
                now_naive()
            ))

            conn.commit()


def get_user_last_list(user_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT user_id, list_type, target_date, updated_at
                FROM user_last_lists
                WHERE user_id = %s
            """, (
                user_id,
            ))

            row = cur.fetchone()

    return normalize_row(row)