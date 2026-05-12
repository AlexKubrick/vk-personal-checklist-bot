import sqlite3
import threading
from datetime import datetime, date, timedelta
from typing import Optional


DB_PATH = "chores.db"

_db = None
_db_lock = threading.Lock()


def get_db():
    global _db

    if _db is None:
        _db = sqlite3.connect(DB_PATH, check_same_thread=False)
        _db.row_factory = sqlite3.Row

    return _db


def now_dt() -> datetime:
    return datetime.now()


def now_str() -> str:
    return now_dt().strftime("%Y-%m-%d %H:%M:%S")


def date_to_str(value: date) -> str:
    return value.strftime("%Y-%m-%d")


def format_date_ru(value: date) -> str:
    return value.strftime("%d.%m.%Y")


def column_exists(table_name: str, column_name: str) -> bool:
    db = get_db()
    rows = db.execute(f"PRAGMA table_info({table_name})").fetchall()
    return any(row["name"] == column_name for row in rows)


def init_db():
    db = get_db()

    with _db_lock:
        db.execute("""
            CREATE TABLE IF NOT EXISTS chores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,

                schedule_type TEXT NOT NULL,
                -- weekly или once

                weekday INTEGER,
                -- 0 понедельник, 1 вторник, ..., 6 воскресенье

                scheduled_date TEXT,
                -- для разовых дел: YYYY-MM-DD

                task_time TEXT,
                -- необязательное время самого дела: HH:MM или NULL

                is_active INTEGER NOT NULL DEFAULT 1,

                created_at TEXT NOT NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS chore_completions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chore_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                completed_at TEXT NOT NULL,

                UNIQUE(chore_id, user_id, date)
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS checklist_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                weekday INTEGER NOT NULL,
                send_time TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,

                UNIQUE(user_id, weekday, send_time)
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS checklist_sends (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                checklist_date TEXT NOT NULL,
                send_time TEXT NOT NULL,
                sent_at TEXT NOT NULL,

                UNIQUE(user_id, checklist_date, send_time)
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS reminder_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,

                target_weekday INTEGER NOT NULL,
                remind_weekday INTEGER NOT NULL,
                remind_time TEXT NOT NULL,

                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS reminder_sends (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                reminder_rule_id INTEGER NOT NULL,
                remind_date TEXT NOT NULL,
                sent_at TEXT NOT NULL,

                UNIQUE(user_id, reminder_rule_id, remind_date)
            )
        """)

        # Мягкая миграция, если раньше запускалась старая версия.
        if not column_exists("chores", "task_time"):
            db.execute("ALTER TABLE chores ADD COLUMN task_time TEXT")

        if not column_exists("chores", "created_at"):
            db.execute("ALTER TABLE chores ADD COLUMN created_at TEXT")
            db.execute("""
                UPDATE chores
                SET created_at = ?
                WHERE created_at IS NULL
            """, (now_str(),))

        if column_exists("chores", "scheduled_time"):
            db.execute("""
                UPDATE chores
                SET task_time = scheduled_time
                WHERE task_time IS NULL
                  AND scheduled_time IS NOT NULL
            """)

        db.commit()


def add_weekly_chore(user_id: int, weekday: int, task_time: Optional[str], title: str):
    db = get_db()

    with _db_lock:
        db.execute("""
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
            VALUES (?, ?, 'weekly', ?, NULL, ?, 1, ?)
        """, (
            user_id,
            title,
            weekday,
            task_time,
            now_str()
        ))

        db.commit()


def add_once_chore(user_id: int, scheduled_date: str, task_time: Optional[str], title: str):
    db = get_db()

    with _db_lock:
        db.execute("""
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
            VALUES (?, ?, 'once', NULL, ?, ?, 1, ?)
        """, (
            user_id,
            title,
            scheduled_date,
            task_time,
            now_str()
        ))

        db.commit()


def delete_chore(user_id: int, chore_id: int) -> bool:
    db = get_db()

    with _db_lock:
        cursor = db.execute("""
            UPDATE chores
            SET is_active = 0
            WHERE id = ?
              AND user_id = ?
              AND is_active = 1
        """, (
            chore_id,
            user_id
        ))

        db.commit()

        return cursor.rowcount > 0


def chore_belongs_to_date(chore, target_date: date) -> bool:
    if chore["schedule_type"] == "weekly":
        return chore["weekday"] == target_date.weekday()

    if chore["schedule_type"] == "once":
        return chore["scheduled_date"] == date_to_str(target_date)

    return False


def mark_chore_done(user_id: int, chore_id: int, target_date: date) -> str:
    """
    Возвращает:
    ok — успешно
    not_found — дело не найдено
    wrong_day — дело есть, но оно не на выбранную дату
    """
    db = get_db()
    target_date_str = date_to_str(target_date)

    with _db_lock:
        chore = db.execute("""
            SELECT
                id,
                user_id,
                schedule_type,
                weekday,
                scheduled_date
            FROM chores
            WHERE id = ?
              AND user_id = ?
              AND is_active = 1
        """, (
            chore_id,
            user_id
        )).fetchone()

        if not chore:
            return "not_found"

        if not chore_belongs_to_date(chore, target_date):
            return "wrong_day"

        db.execute("""
            INSERT OR IGNORE INTO chore_completions (
                chore_id,
                user_id,
                date,
                completed_at
            )
            VALUES (?, ?, ?, ?)
        """, (
            chore_id,
            user_id,
            target_date_str,
            now_str()
        ))

        db.commit()

    return "ok"


def get_checklist_for_date(user_id: int, target_date: date):
    db = get_db()
    weekday = target_date.weekday()
    target_date_str = date_to_str(target_date)

    with _db_lock:
        rows = db.execute("""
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
                AND cc.date = ?
            WHERE c.user_id = ?
              AND c.is_active = 1
              AND (
                    (c.schedule_type = 'weekly' AND c.weekday = ?)
                    OR
                    (c.schedule_type = 'once' AND c.scheduled_date = ?)
              )
            ORDER BY
                CASE WHEN c.task_time IS NULL THEN 1 ELSE 0 END,
                c.task_time,
                c.id
        """, (
            target_date_str,
            user_id,
            weekday,
            target_date_str
        )).fetchall()

    return rows


def get_all_active_chores(user_id: int):
    db = get_db()

    with _db_lock:
        rows = db.execute("""
            SELECT
                id,
                title,
                schedule_type,
                weekday,
                scheduled_date,
                task_time
            FROM chores
            WHERE user_id = ?
              AND is_active = 1
            ORDER BY
                schedule_type,
                weekday,
                scheduled_date,
                CASE WHEN task_time IS NULL THEN 1 ELSE 0 END,
                task_time,
                id
        """, (
            user_id,
        )).fetchall()

    return rows


def set_checklist_rule(user_id: int, weekday: int, send_time: str):
    db = get_db()

    with _db_lock:
        db.execute("""
            INSERT OR IGNORE INTO checklist_rules (
                user_id,
                weekday,
                send_time,
                is_active,
                created_at
            )
            VALUES (?, ?, ?, 1, ?)
        """, (
            user_id,
            weekday,
            send_time,
            now_str()
        ))

        db.commit()


def get_due_checklist_rules(current_weekday: int, current_time: str):
    db = get_db()

    with _db_lock:
        rows = db.execute("""
            SELECT
                id,
                user_id,
                weekday,
                send_time
            FROM checklist_rules
            WHERE is_active = 1
              AND weekday = ?
              AND send_time = ?
        """, (
            current_weekday,
            current_time
        )).fetchall()

    return rows


def was_checklist_sent(user_id: int, checklist_date: str, send_time: str) -> bool:
    db = get_db()

    with _db_lock:
        row = db.execute("""
            SELECT id
            FROM checklist_sends
            WHERE user_id = ?
              AND checklist_date = ?
              AND send_time = ?
        """, (
            user_id,
            checklist_date,
            send_time
        )).fetchone()

    return row is not None


def mark_checklist_sent(user_id: int, checklist_date: str, send_time: str):
    db = get_db()

    with _db_lock:
        db.execute("""
            INSERT OR IGNORE INTO checklist_sends (
                user_id,
                checklist_date,
                send_time,
                sent_at
            )
            VALUES (?, ?, ?, ?)
        """, (
            user_id,
            checklist_date,
            send_time,
            now_str()
        ))

        db.commit()


def add_weekly_reminder_rule(
    user_id: int,
    target_weekday: int,
    remind_weekday: int,
    remind_time: str
):
    db = get_db()

    with _db_lock:
        db.execute("""
            INSERT INTO reminder_rules (
                user_id,
                target_weekday,
                remind_weekday,
                remind_time,
                is_active,
                created_at
            )
            VALUES (?, ?, ?, ?, 1, ?)
        """, (
            user_id,
            target_weekday,
            remind_weekday,
            remind_time,
            now_str()
        ))

        db.commit()


def get_due_reminder_rules(current_weekday: int, current_time: str):
    db = get_db()

    with _db_lock:
        rows = db.execute("""
            SELECT
                id,
                user_id,
                target_weekday,
                remind_weekday,
                remind_time
            FROM reminder_rules
            WHERE is_active = 1
              AND remind_weekday = ?
              AND remind_time = ?
        """, (
            current_weekday,
            current_time
        )).fetchall()

    return rows


def was_reminder_sent(user_id: int, rule_id: int, remind_date: str) -> bool:
    db = get_db()

    with _db_lock:
        row = db.execute("""
            SELECT id
            FROM reminder_sends
            WHERE user_id = ?
              AND reminder_rule_id = ?
              AND remind_date = ?
        """, (
            user_id,
            rule_id,
            remind_date
        )).fetchone()

    return row is not None


def mark_reminder_sent(user_id: int, rule_id: int, remind_date: str):
    db = get_db()

    with _db_lock:
        db.execute("""
            INSERT OR IGNORE INTO reminder_sends (
                user_id,
                reminder_rule_id,
                remind_date,
                sent_at
            )
            VALUES (?, ?, ?, ?)
        """, (
            user_id,
            rule_id,
            remind_date,
            now_str()
        ))

        db.commit()


def get_next_date_for_weekday(from_date: date, target_weekday: int) -> date:
    days_ahead = target_weekday - from_date.weekday()

    if days_ahead <= 0:
        days_ahead += 7

    return from_date + timedelta(days=days_ahead)