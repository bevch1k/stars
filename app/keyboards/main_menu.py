from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.emoji import ButtonIcons
from app.text_crypto import obfuscate_plain


def get_main_menu_keyboard() -> InlineKeyboardMarkup:
    """Build the main menu inline keyboard for the TG Stars bot."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=obfuscate_plain("Купить TG Stars"),
        callback_data="menu:stars",
        icon_custom_emoji_id=ButtonIcons.STARS,
    )
    builder.button(
        text=obfuscate_plain("Дополнительно"),
        callback_data="menu:more",
        icon_custom_emoji_id=ButtonIcons.MORE,
    )
    builder.adjust(1, 1)
    return builder.as_markup()


def get_back_to_menu_keyboard(label: str = "Назад в меню") -> InlineKeyboardMarkup:
    """Build a single-button keyboard returning to the main menu."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=obfuscate_plain(label),
        callback_data="menu:main",
        icon_custom_emoji_id=ButtonIcons.BACK,
    )
    return builder.as_markup()
