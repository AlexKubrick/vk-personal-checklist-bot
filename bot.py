import threading

import vk_api
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType

from app import db
from app.config import VK_GROUP_TOKEN, VK_GROUP_ID
from app.core.phrases import SYSTEM_ERROR_TEXT
from app.services.handlers import handle_message
from app.services.scheduler import checklist_loop, reminder_rules_loop, free_reminder_loop
from app.vk.keyboards import main_keyboard
from app.vk.senders import send_message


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