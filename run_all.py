"""
Одной командой запускает backend (дашборд) и Telegram-бота.
Остановка: Ctrl+C (оба процесса завершатся).

Запуск: python run_all.py
"""
import os
import sys
import signal
import subprocess
import time
from pathlib import Path

_root = Path(__file__).resolve().parent
if not (_root / "backend").exists() and (_root.parent / "backend").exists():
    _root = _root.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))
os.chdir(_root)

# .env
_env_path = _root / ".env"
if not _env_path.exists():
    _env_path = _root / "taskpilot" / ".env"
if _env_path.exists():
    from dotenv import load_dotenv
    load_dotenv(_env_path, override=True)

_backend_proc = None


def _kill_backend():
    global _backend_proc
    if _backend_proc and _backend_proc.poll() is None:
        _backend_proc.terminate()
        try:
            _backend_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _backend_proc.kill()
        _backend_proc = None


def _signal_handler(*_):
    print("\nОстановка...")
    _kill_backend()
    sys.exit(0)


def main():
    global _backend_proc

    port = int(os.getenv("PORT") or os.getenv("API_PORT", "8000"))
    backend_cmd = [
        sys.executable, "-m", "uvicorn",
        "backend.main:app",
        "--host", os.getenv("API_HOST", "0.0.0.0"),
        "--port", str(port),
    ]

    signal.signal(signal.SIGINT, _signal_handler)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, _signal_handler)

    print("Запускаю backend на http://localhost:%s ..." % port)
    _backend_proc = subprocess.Popen(
        backend_cmd,
        cwd=str(_root),
        env=os.environ,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(1.5)
    if _backend_proc.poll() is not None:
        print("Ошибка: backend не запустился. Проверь .env и порт.")
        return 1
    print("Backend запущен. Дашборд: http://localhost:%s" % port)
    print("Запускаю бота... (остановка: Ctrl+C)\n")

    try:
        from bot.main import main as bot_main
        import asyncio
        asyncio.run(bot_main())
    finally:
        _kill_backend()


if __name__ == "__main__":
    sys.exit(main() or 0)
