import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from api_client import AfishaApiClient
from config import Config
from handlers import router
from storage import SettingsStorage


async def main() -> None:
    """Настраивает зависимости и запускает обработку Telegram-обновлений."""
    config = Config.from_env()
    bot = Bot(config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dispatcher = Dispatcher(storage=MemoryStorage())
    dispatcher.include_router(router)
    dispatcher["api"] = AfishaApiClient(config.api_url)
    dispatcher["settings_storage"] = SettingsStorage(config.settings_file)
    await dispatcher.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Бот остановлен")
