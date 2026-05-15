import os
from zoneinfo import ZoneInfo

from dotenv import load_dotenv, find_dotenv


load_dotenv(find_dotenv())

VK_GROUP_TOKEN = os.getenv("VK_GROUP_TOKEN")
VK_GROUP_ID = os.getenv("VK_GROUP_ID")

if not VK_GROUP_TOKEN:
    raise RuntimeError("Не найден VK_GROUP_TOKEN в .env")

if not VK_GROUP_ID:
    raise RuntimeError("Не найден VK_GROUP_ID в .env")


TIMEZONE = ZoneInfo("Asia/Novosibirsk")

MORNING_CHECKLIST_TIME = "13:00"
EVENING_CHECKLIST_TIME = "23:00"