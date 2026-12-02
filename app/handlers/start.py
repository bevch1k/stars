from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.database import upsert_user
from app.handlers.stars import build_stars_list_text
from app.keyboards.stars import get_stars_packages_keyboard

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, db_path: str) -> None:
    """Register user and display the TG Stars packages menu."""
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
