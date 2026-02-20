import asyncio
import os

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramNetworkError
from dotenv import load_dotenv

from .handlers.cancel import router as cancel_router
from .handlers.start import router as start_router
from .handlers.create_task import router as create_task_router
from .handlers.my_tasks import router as my_tasks_router
from .handlers.today import router as today_router
from .handlers.clear_chat import router as clear_chat_router
from .handlers.ui_collapse import router as ui_collapse_router
from .handlers.panel import router as panel_router


load_dotenv()


async def main():
    token = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("BOT_TOKEN или TELEGRAM_BOT_TOKEN не найден в .env")

    bot = Bot(token=token)
    await bot.delete_webhook(drop_pending_updates=True)
    dp = Dispatcher()

    # подключаем роутеры (экраны)
    dp.include_router(panel_router)          # <-- 1) ВСЕГДА ПЕРВЫЙ
    
    dp.include_router(cancel_router)
    dp.include_router(ui_collapse_router)
    dp.include_router(clear_chat_router)
    dp.include_router(start_router)
    dp.include_router(my_tasks_router)
    dp.include_router(today_router)
    dp.include_router(create_task_router)


    # SQLite db_init больше не нужен — мы переехали на Supabase/PostgreSQL через db.py (asyncpg)

    while True:
        try:
            await dp.start_polling(bot)
        except TelegramNetworkError as e:
            print(f"[NETWORK] {e}. Переподключаюсь через 3 секунды...")
            await asyncio.sleep(3)
        except Exception as e:
            print(f"[FATAL] {type(e).__name__}: {e}")
            raise


if __name__ == "__main__":
    asyncio.run(main())
