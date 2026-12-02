import tempfile
import unittest
from pathlib import Path

from app.database import (
    create_order,
    get_active_products,
    get_order_by_id,
    init_db,
    mark_order_paid,
    upsert_product,
    upsert_user,
)
from app.emoji import ButtonIcons
from app.handlers.stars import (
    build_custom_stars_text,
    build_stars_list_text,
    build_stars_package_text,
)
from app.keyboards.buy import get_currency_keyboard
from app.keyboards.main_menu import get_main_menu_keyboard
from app.keyboards.stars import (
    get_stars_package_detail_keyboard,
    get_stars_packages_keyboard,
    get_stars_recipient_keyboard,
)
from app.services.ton_payments import calculate_rub_amount
from app.stars_catalog import (
    STARS_PACKAGE_BY_SLUG,
    STARS_PACKAGES,
    calculate_stars_price_rub,
)
from app.text_crypto import obfuscate_plain


class TestStarsBot(unittest.TestCase):
    def test_main_menu_and_stars_keyboards(self) -> None:
        main_kb = get_main_menu_keyboard()
        self.assertEqual(main_kb.inline_keyboard[0][0].text, obfuscate_plain("Купить TG Stars"))
        self.assertEqual(main_kb.inline_keyboard[0][0].callback_data, "menu:stars")
        self.assertEqual(main_kb.inline_keyboard[0][0].icon_custom_emoji_id, ButtonIcons.STARS)
        self.assertEqual(main_kb.inline_keyboard[1][0].callback_data, "menu:more")

        stars_kb = get_stars_packages_keyboard()
        self.assertEqual(stars_kb.inline_keyboard[0][0].callback_data, "sp:pkg:stars_50")
        self.assertEqual(stars_kb.inline_keyboard[-2][0].text, obfuscate_plain("Своё Количество"))
        self.assertEqual(stars_kb.inline_keyboard[-2][0].style, "success")
        self.assertEqual(stars_kb.inline_keyboard[-2][0].icon_custom_emoji_id, ButtonIcons.CUSTOM_STARS)
        self.assertEqual(stars_kb.inline_keyboard[-1][0].callback_data, "menu:main")

        recipient_kb = get_stars_recipient_keyboard("tester")
        self.assertEqual(recipient_kb.inline_keyboard[0][0].text, obfuscate_plain("Мой Аккаунт"))
        self.assertEqual(recipient_kb.inline_keyboard[0][0].icon_custom_emoji_id, ButtonIcons.MY_ACCOUNT)
        self.assertEqual(recipient_kb.inline_keyboard[0][0].style, "success")
        self.assertEqual(recipient_kb.inline_keyboard[0][0].callback_data, "sp:self")
        self.assertEqual(recipient_kb.inline_keyboard[1][0].callback_data, "menu:stars")

        detail_kb = get_stars_package_detail_keyboard(STARS_PACKAGE_BY_SLUG["stars_50"])
        self.assertEqual(detail_kb.inline_keyboard[0][0].style, "success")
        self.assertEqual(detail_kb.inline_keyboard[0][0].callback_data, "sp:pay:stars_50")
        self.assertEqual(detail_kb.inline_keyboard[1][0].callback_data, "sp:pkg:stars_50")

        currency_kb = get_currency_keyboard(1, "stars_50", 0.58, 0.6, 57)
        self.assertEqual(currency_kb.inline_keyboard[0][0].text, obfuscate_plain("Оплатить 57 RUB"))
        self.assertEqual(currency_kb.inline_keyboard[-1][0].callback_data, "sp:info:stars_50")

    def test_stars_texts_and_pricing(self) -> None:
        self.assertEqual(calculate_stars_price_rub(50), 57)
        self.assertEqual(calculate_stars_price_rub(350), 399)
        self.assertEqual(calculate_rub_amount(5.0, 98.4), 490)
        self.assertIn(ButtonIcons.STARS, build_stars_list_text())
        self.assertIn("5883964170268840032", build_stars_package_text("stars_50", "tester"))
        self.assertIn("5778318458802409852", build_custom_stars_text(350, 399, "tester"))


class TestStarsDatabase(unittest.IsolatedAsyncioTestCase):
    async def test_stars_products_and_custom_upsert(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = str(Path(tmpdir) / "stars.db")
            await init_db(db_path)
            await upsert_user(db_path, tg_id=1, username="tester", full_name="Test User")

            products = await get_active_products(db_path)
            self.assertEqual(len(products), len(STARS_PACKAGES))

            await upsert_product(
                db_path=db_path,
                slug="stars_custom_350",
                title="350 TG Stars",
                description="Пополнение баланса на 350 Telegram Stars",
                price_usdt=4.07,
            )
            products_after = await get_active_products(db_path)
            self.assertEqual(len(products_after), len(STARS_PACKAGES) + 1)

            order_id = await create_order(
                db_path=db_path,
                tg_id=1,
                product_id=products_after[0]["id"],
                currency="USDT",
                amount=0.58,
                memo_code="ORD-STARS1",
            )
            order = await get_order_by_id(db_path, order_id)
            self.assertIsNotNone(order)
            self.assertTrue(await mark_order_paid(db_path, order_id, "tx_stars_1"))
