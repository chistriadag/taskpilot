"""
Создаёт таблицы в БД по database/schema.sql. Использование: python run_schema.py
Подхватывает .env из корня проекта или из папки taskpilot/.
"""
import asyncio
import os
import sys
from pathlib import Path

_root = Path(__file__).resolve().parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

_env_path = _root / ".env"
if not _env_path.exists():
    _env_path = _root / "taskpilot" / ".env"

from dotenv import load_dotenv
load_dotenv(_env_path, override=True)

import asyncpg


async def main():
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL не найден в .env")
        return 1

    schema_file = _root / "database" / "schema.sql"
    if not schema_file.exists():
        print("Файл database/schema.sql не найден")
        return 1

    sql = schema_file.read_text(encoding="utf-8")

    def strip_comments(text: str) -> str:
        """Удаляет строки, целиком являющиеся комментариями."""
        return "\n".join(
            line for line in text.splitlines()
            if line.strip() and not line.strip().startswith("--")
        )

    statements = []
    for s in sql.split(";"):
        s = strip_comments(s).strip()
        if s:
            statements.append(s)

    print("Подключение к БД...")
    try:
        conn = await asyncpg.connect(url)
    except Exception as e:
        print("Ошибка подключения:", e)
        return 1

    try:
        for st in statements:
            if st:
                await conn.execute(st)
        print("Таблицы tasks и link_codes созданы (или уже существуют).")
        return 0
    except Exception as e:
        print("Ошибка при выполнении схемы:", e)
        return 1
    finally:
        await conn.close()


if __name__ == "__main__":
    exit(asyncio.run(main()))
