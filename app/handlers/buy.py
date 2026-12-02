import logging
import secrets

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from app.config import Settings
from app.database import (
    create_order,
    get_order_by_id,
    get_product_by_id,
    get_product_by_slug,
    mark_order_paid,
    upsert_user,
)
from app.emoji import CurrencyEmojis, TextEmojis, tg_emoji
from app.keyboards.buy import (
    get_currency_keyboard,
    get_invoice_keyboard,
)
from app.keyboards.main_menu import get_back_to_menu_keyboard
from app.services.ton_payments import (
    TON_DECIMALS,
    USDT_DECIMALS,
    build_wallet_transfer_urls,
    calculate_gram_amount,
    calculate_rub_amount,
    find_matching_jetton_payment,
    find_matching_ton_payment,
    get_ton_price_usd,
    get_usd_rub_rate,
    to_jetton_units,
)
from app.stars_catalog import STARS_PACKAGE_BY_SLUG, calculate_stars_price_rub
from app.text_crypto import obfuscate_html, obfuscate_plain

logger = logging.getLogger(__name__)
router = Router(name="buy")


async def render_currency_selection(
    message: Message,
    db_path: str,
    settings: Settings,
    slug: str,
    *,
    edit: bool = True,
    recipient_username: str | None = None,
) -> bool:
    """Render product details and currency options (RUB / USDT / GRAM)."""
    product = await get_product_by_slug(db_path, slug)
    if product is None:
        return False

    price_usdt = float(product["price_usdt"])
    price_gram: float | None = None
    gram_line = f"{CurrencyEmojis.GRAM} <b>GRAM: временно недоступен</b>"
    rub_line = f"{CurrencyEmojis.RUB} <b>RUB: временно недоступен</b>"

    try:
        ton_usd = await get_ton_price_usd(settings.tonapi_key)
        price_gram = calculate_gram_amount(price_usdt, ton_usd)
        gram_formatted = f"{price_gram:,.1f}".replace(",", " ")
        gram_line = f"{CurrencyEmojis.GRAM} <b>GRAM: {gram_formatted} GRAM</b>"
    except Exception as exc:
        logger.warning("Failed to fetch TON/GRAM rate: %s", exc)

    fixed_rub: int | None = None
    if slug in STARS_PACKAGE_BY_SLUG:
        fixed_rub = STARS_PACKAGE_BY_SLUG[slug].price_rub
    elif slug.startswith("stars_custom_"):
        raw_amount = slug.removeprefix("stars_custom_")
        if raw_amount.isdigit():
            fixed_rub = calculate_stars_price_rub(int(raw_amount))

    if fixed_rub is not None:
        price_rub: int | None = fixed_rub
        rub_formatted = f"{price_rub:,}".replace(",", " ")
        rub_line = f"{CurrencyEmojis.RUB} <b>RUB: {rub_formatted} RUB</b>"
    else:
        price_rub = None
        try:
            usd_rub = await get_usd_rub_rate(settings.tonapi_key)
            price_rub = calculate_rub_amount(price_usdt, usd_rub)
            rub_formatted = f"{price_rub:,}".replace(",", " ")
            rub_line = f"{CurrencyEmojis.RUB} <b>RUB: {rub_formatted} RUB</b>"
        except Exception as exc:
            logger.warning("Failed to fetch USD/RUB rate: %s", exc)

    text = obfuscate_html(
        f"<b>{TextEmojis.CROWN} {product['title']}\n"
        f"Выберите способ оплаты:\n"
        f"{rub_line}\n"
        f"{CurrencyEmojis.USDT} USDT: {price_usdt:g} USDT\n"
        f"{gram_line}</b>"
    )
    markup = get_currency_keyboard(
        product["id"],
        product["slug"],
        price_usdt,
        price_gram,
        price_rub,
    )
    if edit:
        await message.edit_text(text=text, reply_markup=markup)
    else:
        await message.answer(text=text, reply_markup=markup)
    return True


@router.callback_query(F.data.startswith("buy:slug:"))
async def cb_select_product_by_slug(
    callback: CallbackQuery,
    db_path: str,
    settings: Settings,
) -> None:
    """Show product details and currency options (RUB / USDT / GRAM)."""
    if callback.data is None or callback.message is None:
        await callback.answer()
        return

    slug = callback.data.split(":", 2)[2]
    found = await render_currency_selection(
        callback.message,
        db_path,
        settings,
        slug,
        edit=True,
    )
    if not found:
        await callback.answer(obfuscate_plain("Товар не найден."), show_alert=True)
        return
    await callback.answer()


@router.callback_query(F.data.startswith("buy:rub:"))
async def cb_pay_rub_placeholder(callback: CallbackQuery) -> None:
    """Inform user that RUB payment is coming soon."""
    await callback.answer(
        obfuscate_plain("Оплата в рублях скоро будет доступна."),
        show_alert=True,
    )


@router.callback_query(F.data.startswith("buy:pay:"))
async def cb_create_invoice(
    callback: CallbackQuery,
    db_path: str,
    settings: Settings,
) -> None:
    """Create a pending order and display TON payment instructions."""
    if callback.data is None or callback.message is None or callback.from_user is None:
        await callback.answer()
        return

    parts = callback.data.split(":")
    if len(parts) != 4 or parts[3] not in {"USDT", "GRAM"}:
        await callback.answer(obfuscate_plain("Некорректные параметры оплаты."), show_alert=True)
        return

    if not settings.ton_wallet_address:
        await callback.answer(
            obfuscate_plain("Кошелёк приёма оплаты (TON_WALLET_ADDRESS) ещё не настроен в .env."),
            show_alert=True,
        )
        return

    try:
        product_id = int(parts[2])
    except ValueError:
        await callback.answer(obfuscate_plain("Некорректный товар."), show_alert=True)
        return
    currency = parts[3]

    product = await get_product_by_id(db_path, product_id)
    if product is None:
        await callback.answer(obfuscate_plain("Товар не найден."), show_alert=True)
        return

    user = callback.from_user
    await upsert_user(db_path, user.id, user.username, user.full_name)

    price_usdt = float(product["price_usdt"])
    if currency == "USDT":
        amount = price_usdt
        decimals = USDT_DECIMALS
        currency_emoji = CurrencyEmojis.USDT
    else:
        try:
            ton_usd = await get_ton_price_usd(settings.tonapi_key)
        except Exception as exc:
            logger.warning("Failed to fetch TON/GRAM rate for invoice: %s", exc)
            await callback.answer(obfuscate_plain("Не удалось получить актуальный курс GRAM."), show_alert=True)
            return
        amount = calculate_gram_amount(price_usdt, ton_usd)
        decimals = TON_DECIMALS
        currency_emoji = CurrencyEmojis.GRAM

    memo_code = f"ORD-{secrets.token_hex(4).upper()}"
    order_id = await create_order(
        db_path=db_path,
        tg_id=user.id,
        product_id=product_id,
        currency=currency,
        amount=amount,
        memo_code=memo_code,
    )

    amount_units = to_jetton_units(amount, decimals)
    wallet_urls = build_wallet_transfer_urls(
        recipient_wallet=settings.ton_wallet_address,
        amount_units=amount_units,
        memo_code=memo_code,
        jetton_master=settings.usdt_jetton_master if currency == "USDT" else None,
    )
    amount_copy = f"{amount:g}" if currency == "USDT" else f"{amount:.1f}"

    text = obfuscate_html(
        f"<b>{TextEmojis.FIRE} Счёт на оплату\n\n"
        f"Сервис: {product['title']}\n"
        f"Сумма:</b> <code>{amount_copy}</code> <b>{currency} {currency_emoji}\n"
        f"Сеть: TON {CurrencyEmojis.TON}\n"
        f"Кошелёк:</b> <code>{settings.ton_wallet_address}</code>\n"
        f"<b>Комментарий (Memo):</b> <code>{memo_code}</code>\n\n"
        f"<b>Выберите ваш TON-кошелёк ниже или переведите вручную по реквизитам (обязательно укажите Memo).</b>"
    )
    await callback.message.edit_text(
        text=text,
        reply_markup=get_invoice_keyboard(order_id, wallet_urls, product.get("slug")),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("buy:check:"))
async def cb_check_payment(
    callback: CallbackQuery,
    db_path: str,
    settings: Settings,
) -> None:
    """Verify incoming TON Jetton payment via TonAPI and activate access."""
    if callback.data is None or callback.message is None:
        await callback.answer()
        return

    try:
        order_id = int(callback.data.split(":")[2])
    except (IndexError, ValueError):
        await callback.answer(obfuscate_plain("Некорректный заказ."), show_alert=True)
        return

    order = await get_order_by_id(db_path, order_id)
    if order is None or callback.from_user is None or order["user_tg_id"] != callback.from_user.id:
        await callback.answer(obfuscate_plain("Заказ не найден."), show_alert=True)
        return

    if order["status"] == "paid":
        await callback.message.edit_text(
            text=obfuscate_html(
                f"<b>✅ Оплата подтверждена! Доступ к «{order['product_title']}» активирован.</b>"
            ),
            reply_markup=get_back_to_menu_keyboard(),
        )
        await callback.answer()
        return

    currency = order["currency"]
    decimals = USDT_DECIMALS if currency == "USDT" else TON_DECIMALS
    expected_units = to_jetton_units(float(order["amount"]), decimals)

    try:
        if currency == "USDT":
            tx_hash = await find_matching_jetton_payment(
                recipient_wallet=settings.ton_wallet_address,
                jetton_master=settings.usdt_jetton_master,
                expected_units=expected_units,
                memo_code=order["memo_code"],
                tonapi_key=settings.tonapi_key,
            )
        else:
            tx_hash = await find_matching_ton_payment(
                recipient_wallet=settings.ton_wallet_address,
                expected_units=expected_units,
                memo_code=order["memo_code"],
                tonapi_key=settings.tonapi_key,
            )
    except Exception as exc:
        logger.warning("TonAPI payment check failed: %s", exc)
        await callback.answer(
            obfuscate_plain("Ошибка при проверке платежа в сети TON. Попробуйте через пару секунд."),
            show_alert=True,
        )
        return

    if tx_hash is None:
        await callback.answer(
            obfuscate_plain(
                "Платёж пока не найден. Если вы уже перевели средства, подождите 10–20 секунд и нажмите снова."
            ),
            show_alert=True,
        )
        return

    updated = await mark_order_paid(db_path, order_id, tx_hash)
    if not updated:
        await callback.answer(
            obfuscate_plain("Не удалось подтвердить платёж (транзакция уже использована)."),
            show_alert=True,
        )
        return

    await callback.message.edit_text(
        text=obfuscate_html(
            f"<b>✅ Оплата подтверждена!\n\n"
            f"Доступ к «{order['product_title']}» активирован.</b>"
        ),
        reply_markup=get_back_to_menu_keyboard(),
    )
    await callback.answer(obfuscate_plain("Оплата подтверждена!"))
