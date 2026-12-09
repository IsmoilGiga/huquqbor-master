"""Telegram botini ishga tushirish: `python manage.py run_bot` (long polling).
TELEGRAM_BOT_TOKEN .env da bo'lishi kerak; token hech qachon kodga yozilmaydi."""
import asyncio
import logging

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "HuquqBor Telegram botini ishga tushiradi"

    def handle(self, *args, **opts):
        if not settings.TELEGRAM_BOT_TOKEN:
            raise CommandError("TELEGRAM_BOT_TOKEN berilmagan. BotFather'dan token olib .env ga yozing.")
        from aiogram import Bot, Dispatcher
        from aiogram.client.default import DefaultBotProperties
        from aiogram.enums import ParseMode
        from aiogram.types import BotCommand

        from app.services.telegram_bot import router

        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

        async def main():
            bot = Bot(settings.TELEGRAM_BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
            dp = Dispatcher()
            dp.include_router(router)
            await bot.set_my_commands([BotCommand(command="start", description="Boshlash"),
                                       BotCommand(command="sos", description="Shoshilinch yordam"),
                                       BotCommand(command="help", description="Yordam")])
            self.stdout.write(self.style.SUCCESS("HuquqBor bot ishga tushdi (Ctrl+C — to'xtatish)"))
            await dp.start_polling(bot)

        try:
            asyncio.run(main())
        except KeyboardInterrupt:
            pass
