"""
Запуск бота из корня проекта. Использование: python run_bot.py
"""
import sys
from pathlib import Path

# Корень проекта (папка, где лежат bot/, backend/, .env)
_root = Path(__file__).resolve().parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

if __name__ == "__main__":
    import asyncio
    from bot.main import main
    asyncio.run(main())
