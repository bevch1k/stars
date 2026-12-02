import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from app.config import load_settings
from app.database import init_db
from app.handlers import buy, stars, start
from app.services.ton_payments import close_http_client


async def main() -> None:
    """Initialize database and run TG Stars bot polling."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    settings = load_settings()
    await init_db(settings.db_path)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp["db_path"] = settings.db_path
    dp["settings"] = settings

    dp.include_router(start.router)
    dp.include_router(stars.router)
    dp.include_router(buy.router)

    try:
        await dp.start_polling(bot)
    finally:
        await close_http_client()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
