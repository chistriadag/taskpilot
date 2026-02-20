import os
import asyncio
import sys
from pathlib import Path

import asyncpg
from dotenv import load_dotenv

_root = Path(__file__).resolve().parent
_env_path = _root / ".env"
if not _env_path.exists():
    _env_path = _root / "taskpilot" / ".env"
load_dotenv(_env_path, override=True)

async def main():
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL not found")
        return

    print("Connecting to DB...")
    conn = await asyncpg.connect(url)
    value = await conn.fetchval("SELECT 1")
    print("DB_OK:", value)
    await conn.close()

asyncio.run(main())
