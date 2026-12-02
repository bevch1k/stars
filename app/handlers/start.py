from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message

from app.database import upsert_user
from app.emoji import TextEmojis, tg_emoji
from app.keyboards.main_menu import get_back_to_menu_keyboard, get_main_menu_keyboard
from app.keyboards.stars import get_stars_packages_keyboard
from app.text_crypto import obfuscate_html

router = Router(name="start")

MAIN_MENU_TEXT = obfuscate_html(
    f"<b>{TextEmojis.WELCOME} Добро пожаловать\n"
    "Выберите нужный раздел ниже:</b>"
)


def _emoji_line(ids: tuple[str, ...]) -> str:
    return "".join(tg_emoji(emoji_id, "🔆") for emoji_id in ids)


LISTING_DIVIDER = _emoji_line(
    (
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

MORE_TEXT = (
    obfuscate_html(f'{tg_emoji("5443038326535759644", "💬")} <b>Дополнительная Информация</b>')
    + f"\n{LISTING_DIVIDER}\n"
    + obfuscate_html(f'{tg_emoji("5408894951440279259", "1️⃣")} <b>Служба поддержки</b> – ')
    + "tservicesupp@gmail.com\n"
    + obfuscate_html(
        f'{tg_emoji("5411585799990830248", "2️⃣")} <b>Политика конфиденциальности</b> – '
        f'<a href="https://telegra.ph/Politika-konfidencialnosti-12-01-119"><i>ССЫЛКА</i></a>\n'
        f'{tg_emoji("5409189019261103031", "3️⃣")} <b>Пользовательское соглашение</b> – '
        f'<a href="https://telegra.ph/Polzovatelskoe-soglashenie-12-02-40"><i>ССЫЛКА</i></a>'
    )
)


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, db_path: str) -> None:
    """Register user and display the TG Stars packages menu."""
    from app.handlers.stars import build_stars_list_text

    await state.clear()
    user = message.from_user
    if user is not None:
        await upsert_user(
            db_path=db_path,
            tg_id=user.id,
            username=user.username,
            full_name=user.full_name,
        )

    await message.answer(
        text=build_stars_list_text(),
        reply_markup=get_stars_packages_keyboard(),
        disable_web_page_preview=True,
    )


@router.callback_query(F.data == "menu:main")
async def cb_main_menu(callback: CallbackQuery, state: FSMContext) -> None:
    """Return to the main menu by editing the current message."""
    await state.clear()
    if callback.message is not None:
        await callback.message.edit_text(
            text=MAIN_MENU_TEXT,
            reply_markup=get_main_menu_keyboard(),
        )
    await callback.answer()


@router.callback_query(F.data == "menu:more")
async def cb_more_section(callback: CallbackQuery, state: FSMContext) -> None:
    """Render the Additional Information section."""
    await state.clear()
    if callback.message is not None:
        await callback.message.edit_text(
            text=MORE_TEXT,
            reply_markup=get_back_to_menu_keyboard(),
            disable_web_page_preview=True,
        )
    await callback.answer()
