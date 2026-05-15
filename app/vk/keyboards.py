from vk_api.keyboard import VkKeyboard, VkKeyboardColor

from app.core.phrases import (
    BUTTON_TODAY,
    BUTTON_TOMORROW,
    BUTTON_LIST,
    BUTTON_REMINDERS,
    BUTTON_HELP,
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