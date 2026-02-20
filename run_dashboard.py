"""
Запускает backend и открывает дашборд в браузере.
Запуск: python run_dashboard.py
Дальше в браузере введи код из бота (команда /link).
"""
import os
import sys
import time
import webbrowser
from pathlib import Path

_root = Path(__file__).resolve().parent
if not (_root / "backend").exists() and (_root.parent / "backend").exists():
    _root = _root.parent  # запуск из taskpilot/taskpilot
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))
os.chdir(_root)

# Загружаем .env
_env_path = _root / ".env"
if not _env_path.exists():
    _env_path = _root / "taskpilot" / ".env"
if _env_path.exists():
    from dotenv import load_dotenv
    load_dotenv(_env_path, override=True)

def main():
    port = int(os.getenv("API_PORT", "8000"))
    url = f"http://localhost:{port}/"

    print("Запускаю backend на порту", port, "...")
    print("Через 3 секунды откроется браузер. Введи в нём код из бота (/link).")
    print("Чтобы остановить backend: закрой это окно или нажми Ctrl+C.\n")

    # Запуск uvicorn в процессе (блокирующий)
    import uvicorn
    # Открыть браузер через пару секунд, в отдельном потоке
    import threading
    def open_browser():
        time.sleep(2.5)
        webbrowser.open(url)
    threading.Thread(target=open_browser, daemon=True).start()

    uvicorn.run(
        "backend.main:app",
        host=os.getenv("API_HOST", "0.0.0.0"),
        port=port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
