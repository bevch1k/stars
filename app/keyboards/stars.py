from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.emoji import ButtonIcons
from app.stars_catalog import STARS_PACKAGES, StarsPackage
from app.text_crypto import obfuscate_plain


def get_stars_packages_keyboard() -> InlineKeyboardMarkup:
    """Build the keyboard listing preset TG Stars packages plus custom quantity."""
    builder = InlineKeyboardBuilder()
    for pkg in STARS_PACKAGES:
        builder.button(
            text=obfuscate_plain(pkg.button_label),
            callback_data=f"sp:pkg:{pkg.slug}",
            icon_custom_emoji_id=pkg.button_icon_id,
        )
    rows = [2] * (len(STARS_PACKAGES) // 2) + ([1] if len(STARS_PACKAGES) % 2 else [])
    builder.button(
        text=obfuscate_plain("Своё Количество"),
        callback_data="sp:stars:custom",
        icon_custom_emoji_id=ButtonIcons.CUSTOM_STARS,
        style="success",
    )
    rows.append(1)
    builder.adjust(*rows)
    return builder.as_markup()


def get_back_to_menu_keyboard(label: str = "Назад в меню") -> InlineKeyboardMarkup:
    """Build a single-button keyboard returning to the TG Stars menu."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=obfuscate_plain(label),
        callback_data="menu:stars",
        icon_custom_emoji_id=ButtonIcons.BACK,
    )
    return builder.as_markup()


def get_custom_stars_prompt_keyboard() -> InlineKeyboardMarkup:
    """Build the keyboard for entering a custom Stars quantity."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=obfuscate_plain("Назад"),
        callback_data="menu:stars",
        icon_custom_emoji_id=ButtonIcons.BACK,
    )
    builder.adjust(1)
    return builder.as_markup()


def get_stars_recipient_keyboard(own_username: str | None = None) -> InlineKeyboardMarkup:
    """Build the username input menu keyboard for Stars purchase."""
    builder = InlineKeyboardBuilder()
    rows: list[int] = []
    if own_username:
        builder.button(
            text=obfuscate_plain("Мой Аккаунт"),
            callback_data="sp:self",
            icon_custom_emoji_id=ButtonIcons.MY_ACCOUNT,
            style="success",
        )
        rows.append(1)
    builder.button(
        text=obfuscate_plain("Назад"),
        callback_data="menu:stars",
        icon_custom_emoji_id=ButtonIcons.BACK,
    )
    rows.append(1)
    builder.adjust(*rows)
    return builder.as_markup()


def get_stars_package_detail_keyboard(pkg: StarsPackage) -> InlineKeyboardMarkup:
    """Build the package detail keyboard with green 'Купить' at the top."""
    return get_buy_back_keyboard(f"sp:pay:{pkg.slug}", f"sp:pkg:{pkg.slug}")


def get_buy_back_keyboard(buy_callback: str, back_callback: str) -> InlineKeyboardMarkup:
    """Build a detail keyboard with green 'Купить' at the top and a back button."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=obfuscate_plain("Купить"),
        callback_data=buy_callback,
        icon_custom_emoji_id=ButtonIcons.BUY,
        style="success",
    )
    builder.button(
        text=obfuscate_plain("Назад"),
        callback_data=back_callback,
        icon_custom_emoji_id=ButtonIcons.BACK,
    )
    builder.adjust(1, 1)
    return builder.as_markup()
