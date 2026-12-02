import re

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from app.config import Settings
from app.database import upsert_product
from app.emoji import TextEmojis, tg_emoji
from app.handlers.buy import render_currency_selection
from app.keyboards.stars import (
    get_buy_back_keyboard,
    get_custom_stars_prompt_keyboard,
    get_stars_package_detail_keyboard,
    get_stars_packages_keyboard,
    get_stars_recipient_keyboard,
)
from app.stars_catalog import (
    MAX_CUSTOM_STARS,
    MIN_CUSTOM_STARS,
    STARS_PACKAGE_BY_SLUG,
    STARS_PACKAGES,
    calculate_stars_price_rub,
    calculate_stars_price_usdt,
    format_rub,
)
from app.text_crypto import obfuscate_html

router = Router(name="stars")

_PROMPT_EMOJI = tg_emoji("5886451926995833684", "👇")
_RECIPIENT_EMOJI = tg_emoji("5883964170268840032", "👤")
_PRICE_EMOJI = tg_emoji("5778318458802409852", "💵")
_USERNAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{4,31}$")
LISTING_DIVIDER = "".join(
    tg_emoji(emoji_id, "🔆")
    for emoji_id in (
        "5316955666026352421",
        "5318946490742230306",
        "5318946490742230306",
        "5318946490742230306",
        "5318946490742230306",
        "5318946490742230306",
        "5318946490742230306",
        "5318946490742230306",
        "5318946490742230306",
        "5318955102151656972",
    )
)


class StarsOrderState(StatesGroup):
    """FSM states for custom Telegram Stars quantity and recipient username."""

    waiting_amount = State()
    waiting_username = State()


def build_stars_list_text() -> str:
    """Render the TG Stars overview and preset packages."""
    package_lines = "\n".join(
        f"{pkg.text_emoji} <b>{pkg.name}</b> — <b>{format_rub(pkg.price_rub)} ₽</b>"
        for pkg in STARS_PACKAGES
    )
    return obfuscate_html(
        f"<b>{TextEmojis.STARS} TG Stars</b>\n"
        f"{LISTING_DIVIDER}\n"
        "<blockquote><i>Внутренняя валюта Telegram для оплаты подарков, ботов и цифровых сервисов.</i></blockquote>\n"
        f"{package_lines}\n"
        f"{LISTING_DIVIDER}\n"
        f"{_PROMPT_EMOJI} <i>Выберите пакет или укажите своё количество:</i>"
    )


def _recipient_line(recipient_username: str | None) -> str:
    if not recipient_username:
        return ""
    return f"{_RECIPIENT_EMOJI} <b>Получатель:</b> @{recipient_username}\n"


def build_stars_package_text(
    slug: str,
    recipient_username: str | None = None,
) -> str:
    """Render a preset TG Stars package card."""
    pkg = STARS_PACKAGE_BY_SLUG[slug]
    features_block = "\n".join(f"• {item}" for item in pkg.features)
    return obfuscate_html(
        f"<b>{pkg.text_emoji} {pkg.name} {pkg.text_emoji}</b>\n"
        f"{LISTING_DIVIDER}\n"
        f"<blockquote><i>{pkg.short_description}</i></blockquote>\n"
        f"{features_block}\n"
        f"{LISTING_DIVIDER}\n"
        f"{_recipient_line(recipient_username)}"
        f"{_PRICE_EMOJI} <b>Цена:</b> <b>{format_rub(pkg.price_rub)} ₽</b>"
    )


def build_custom_stars_text(
    amount: int,
    price_rub: int,
    recipient_username: str | None = None,
) -> str:
    """Render a custom Telegram Stars package card."""
    formatted_amount = format_rub(amount)
    return obfuscate_html(
        f"<b>{TextEmojis.STARS_ITEM} {formatted_amount} TG Stars {TextEmojis.STARS_ITEM}</b>\n"
        f"{LISTING_DIVIDER}\n"
        f"<blockquote><i>Пополнение баланса на {formatted_amount} Telegram Stars</i></blockquote>\n"
        "• Моментальное зачисление на ваш аккаунт Telegram\n"
        "• Без входа в аккаунт — достаточно только username\n"
        "• Подходит для подарков, мини-приложений и ботов\n"
        f"{LISTING_DIVIDER}\n"
        f"{_recipient_line(recipient_username)}"
        f"{_PRICE_EMOJI} <b>Цена:</b> <b>{format_rub(price_rub)} ₽</b>"
    )


def _username_prompt_text() -> str:
    return obfuscate_html(
        f"<b>{TextEmojis.STARS_ITEM} Получатель TG Stars</b>\n"
        f"{LISTING_DIVIDER}\n"
        "<blockquote><i>Укажите @username аккаунта Telegram, на который нужно зачислить звёзды.</i></blockquote>\n"
        f"{LISTING_DIVIDER}\n"
        f"{_PROMPT_EMOJI} <i>Отправьте @username в чат или выберите свой аккаунт ниже:</i>"
    )


def _build_stars_info_view(
    slug: str,
    recipient_username: str | None,
) -> tuple[str, InlineKeyboardMarkup] | None:
    """Build text and keyboard for Stars package info card before payment."""
    if slug in STARS_PACKAGE_BY_SLUG:
        pkg = STARS_PACKAGE_BY_SLUG[slug]
        return build_stars_package_text(slug, recipient_username), get_stars_package_detail_keyboard(pkg)
    if slug.startswith("stars_custom_"):
        raw_amount = slug.removeprefix("stars_custom_")
        if raw_amount.isdigit():
            amount = int(raw_amount)
            price_rub = calculate_stars_price_rub(amount)
            return (
                build_custom_stars_text(amount, price_rub, recipient_username),
                get_buy_back_keyboard(f"sp:pay:{slug}", "sp:stars:custom_back"),
            )
    return None


async def _render_section(
    callback: CallbackQuery,
    text: str,
    reply_markup: InlineKeyboardMarkup,
) -> None:
    """Edit the current message or fall back to sending a new one."""
    if callback.message is None:
        return
    try:
        await callback.message.edit_text(
            text=text,
            reply_markup=reply_markup,
            disable_web_page_preview=True,
        )
    except TelegramBadRequest:
        await callback.message.answer(
            text=text,
            reply_markup=reply_markup,
            disable_web_page_preview=True,
        )


@router.callback_query(F.data == "menu:stars")
async def cb_stars_menu(callback: CallbackQuery, state: FSMContext) -> None:
    """Open the TG Stars packages menu."""
    await state.clear()
    await callback.answer()
    await _render_section(
        callback,
        build_stars_list_text(),
        get_stars_packages_keyboard(),
    )


@router.callback_query(F.data == "sp:stars:custom")
async def cb_stars_custom_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    """Prompt the user to enter a custom quantity of Telegram Stars."""
    await state.set_state(StarsOrderState.waiting_amount)
    await callback.answer()
    prompt_text = obfuscate_html(
        f"<b>{TextEmojis.STARS_ITEM} Своё Количество TG Stars</b>\n"
        f"{LISTING_DIVIDER}\n"
        f"<blockquote><i>Минимум — {MIN_CUSTOM_STARS} звёзд. Курс: 1 {TextEmojis.STARS} = 1.14 ₽.</i></blockquote>\n"
        f"{_PROMPT_EMOJI} <i>Отправьте нужное количество звёзд числом в чат:</i>"
    )
    await _render_section(
        callback,
        prompt_text,
        get_custom_stars_prompt_keyboard(),
    )


@router.message(StarsOrderState.waiting_amount)
async def msg_stars_custom_amount(
    message: Message,
    state: FSMContext,
    db_path: str,
) -> None:
    """Validate custom Stars quantity and prompt for recipient username."""
    raw_text = (message.text or "").strip().replace(" ", "")
    if not raw_text.isdigit():
        await message.answer(
            obfuscate_html(
                f"Введите целое число от <b>{MIN_CUSTOM_STARS}</b> до <b>{MAX_CUSTOM_STARS:,}</b>."
                .replace(",", " ")
            ),
            reply_markup=get_custom_stars_prompt_keyboard(),
        )
        return

    amount = int(raw_text)
    if amount < MIN_CUSTOM_STARS or amount > MAX_CUSTOM_STARS:
        await message.answer(
            obfuscate_html(
                f"Количество должно быть от <b>{MIN_CUSTOM_STARS}</b> до <b>{MAX_CUSTOM_STARS:,}</b> звёзд."
                .replace(",", " ")
            ),
            reply_markup=get_custom_stars_prompt_keyboard(),
        )
        return

    price_usdt = calculate_stars_price_usdt(amount)
    slug = f"stars_custom_{amount}"
    formatted_amount = format_rub(amount)
    await upsert_product(
        db_path=db_path,
        slug=slug,
        title=f"{formatted_amount} TG Stars",
        description=f"Пополнение баланса на {formatted_amount} Telegram Stars",
        price_usdt=price_usdt,
    )
    await state.set_state(StarsOrderState.waiting_username)
    await state.update_data(stars_slug=slug)
    own_username = message.from_user.username if message.from_user else None
    await message.answer(
        text=_username_prompt_text(),
        reply_markup=get_stars_recipient_keyboard(own_username),
    )


@router.callback_query(F.data == "sp:stars:custom_back")
async def cb_stars_custom_back_to_username(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """Return from custom Stars info card back to username input menu."""
    data = await state.get_data()
    slug = str(data.get("stars_slug") or "")
    if not slug:
        await cb_stars_menu(callback, state)
        return
    await state.set_state(StarsOrderState.waiting_username)
    await callback.answer()
    own_username = callback.from_user.username if callback.from_user else None
    await _render_section(
        callback,
        _username_prompt_text(),
        get_stars_recipient_keyboard(own_username),
    )


@router.callback_query(F.data.startswith("sp:pkg:"))
async def cb_stars_package(callback: CallbackQuery, state: FSMContext) -> None:
    """Open username input menu after selecting a preset Stars package."""
    slug = (callback.data or "").removeprefix("sp:pkg:")
    if slug not in STARS_PACKAGE_BY_SLUG:
        await callback.answer("Тариф не найден", show_alert=True)
        return
    await state.set_state(StarsOrderState.waiting_username)
    await state.update_data(stars_slug=slug)
    own_username = callback.from_user.username if callback.from_user else None
    await callback.answer()
    await _render_section(
        callback,
        _username_prompt_text(),
        get_stars_recipient_keyboard(own_username),
    )


@router.callback_query(F.data == "sp:self")
async def cb_stars_use_own_username(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """Use caller's own Telegram username and show the Stars info card."""
    if callback.from_user is None or not callback.from_user.username:
        await callback.answer("Юзернейм не найден в профиле", show_alert=True)
        return
    data = await state.get_data()
    slug = str(data.get("stars_slug") or "")
    recipient = callback.from_user.username
    await state.set_state(None)
    await state.update_data(stars_slug=slug, stars_recipient=recipient)
    view = _build_stars_info_view(slug, recipient)
    if view is None:
        await callback.answer("Тариф не найден", show_alert=True)
        return
    await callback.answer()
    await _render_section(callback, *view)


@router.message(StarsOrderState.waiting_username)
async def msg_stars_recipient_username(
    message: Message,
    state: FSMContext,
) -> None:
    """Validate recipient @username and show the Stars info card."""
    data = await state.get_data()
    slug = str(data.get("stars_slug") or "")
    raw_username = (message.text or "").strip().lstrip("@")
    own_username = message.from_user.username if message.from_user else None

    if not _USERNAME_RE.match(raw_username):
        await message.answer(
            obfuscate_html(
                "Введите корректный <b>@username</b> (от 5 до 32 символов: латиница, цифры и _)."
            ),
            reply_markup=get_stars_recipient_keyboard(own_username),
        )
        return

    await state.set_state(None)
    await state.update_data(stars_slug=slug, stars_recipient=raw_username)
    view = _build_stars_info_view(slug, raw_username)
    if view is None:
        await message.answer("Тариф не найден.")
        return
    text, markup = view
    await message.answer(text=text, reply_markup=markup)


@router.callback_query(F.data.startswith("sp:info:"))
async def cb_stars_info(callback: CallbackQuery, state: FSMContext) -> None:
    """Show the Stars info card (used when navigating back from payment)."""
    slug = (callback.data or "").removeprefix("sp:info:")
    data = await state.get_data()
    recipient = data.get("stars_recipient")
    view = _build_stars_info_view(slug, recipient if isinstance(recipient, str) else None)
    if view is None:
        await callback.answer("Тариф не найден", show_alert=True)
        return
    await callback.answer()
    await _render_section(callback, *view)


@router.callback_query(F.data.startswith("sp:pay:"))
async def cb_stars_pay(
    callback: CallbackQuery,
    db_path: str,
    settings: Settings,
) -> None:
    """Proceed from Stars info card to payment currency selection."""
    if callback.message is None:
        await callback.answer()
        return
    slug = (callback.data or "").removeprefix("sp:pay:")
    found = await render_currency_selection(
        callback.message,
        db_path,
        settings,
        slug,
        edit=True,
    )
    if not found:
        await callback.answer("Товар не найден", show_alert=True)
        return
    await callback.answer()
