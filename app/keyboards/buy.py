from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.emoji import ButtonIcons
from app.stars_catalog import STARS_PACKAGE_BY_SLUG
from app.text_crypto import obfuscate_plain


def _back_callback_for_slug(product_slug: str | None) -> str:
    if product_slug in STARS_PACKAGE_BY_SLUG or (
        product_slug is not None and product_slug.startswith("stars_custom_")
    ):
        return f"sp:info:{product_slug}"
    return "menu:stars"


def get_currency_keyboard(
    product_id: int,
    product_slug: str | None,
    price_usdt: float,
    price_gram: float | None,
    price_rub: int | None = None,
) -> InlineKeyboardMarkup:
    """Build inline keyboard to select payment currency (RUB, USDT, or GRAM)."""
    builder = InlineKeyboardBuilder()
    rub_label = (
        f"Оплатить {price_rub:,} RUB".replace(",", " ")
        if price_rub is not None
        else "Оплатить в рублях"
    )
    builder.button(
        text=obfuscate_plain(rub_label),
        callback_data=f"buy:rub:{product_id}",
        icon_custom_emoji_id=ButtonIcons.PAY,
    )
    builder.button(
        text=obfuscate_plain(f"Оплатить {price_usdt:g} USDT"),
        callback_data=f"buy:pay:{product_id}:USDT",
        icon_custom_emoji_id=ButtonIcons.PAY,
    )
    if price_gram is not None:
        builder.button(
            text=obfuscate_plain(f"Оплатить {price_gram:,.1f} GRAM".replace(",", " ")),
            callback_data=f"buy:pay:{product_id}:GRAM",
            icon_custom_emoji_id=ButtonIcons.PAY,
        )
    builder.button(
        text=obfuscate_plain("Назад"),
        callback_data=_back_callback_for_slug(product_slug),
        icon_custom_emoji_id=ButtonIcons.BACK,
    )
    builder.adjust(1)
    return builder.as_markup()


def get_invoice_keyboard(
    order_id: int,
    wallet_urls: dict[str, str],
    product_slug: str | None = None,
) -> InlineKeyboardMarkup:
    """Build inline keyboard for an active payment invoice."""
    builder = InlineKeyboardBuilder()
    builder.button(text="Tonkeeper", url=wallet_urls["tonkeeper"])
    builder.button(text="Gram Wallet", url=wallet_urls["gram_wallet"])
    builder.button(text="Walt", url=wallet_urls["walt"])
    builder.button(
        text=obfuscate_plain("Проверить оплату"),
        callback_data=f"buy:check:{order_id}",
        icon_custom_emoji_id=ButtonIcons.CHECK,
    )
    builder.button(
        text=obfuscate_plain("Назад"),
        callback_data=_back_callback_for_slug(product_slug),
        icon_custom_emoji_id=ButtonIcons.BACK,
    )
    builder.adjust(3, 1, 1)
    return builder.as_markup()
