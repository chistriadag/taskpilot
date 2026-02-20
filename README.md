# TaskPilot — система управления задачами

## Что это за проект

TaskPilot — это MVP (минимально жизнеспособный продукт) системы управления задачами. В него входят:

- **Telegram-бот** — создание и просмотр задач прямо в Telegram (aiogram).
- **Веб-дашборд** — управление задачами через браузер (FastAPI + фронтенд).
- **Backend** — API на Python (FastAPI).
- **База данных** — PostgreSQL для хранения задач и пользователей.

Конфигурация хранится в файле `.env`, проект рассчитан на запуск локально на Windows.

---

## Как запустить

1. **Python 3.10+** и **PostgreSQL** установлены.
2. Создать БД и схему:
   ```bash
   createdb taskpilot
   psql -U postgres -d taskpilot -f database/schema.sql
   ```
3. Файл `.env` в корне проекта (скопировать из `.env.example`):
   - `TELEGRAM_BOT_TOKEN` или `BOT_TOKEN` — токен от [@BotFather](https://t.me/BotFather)
   - `DATABASE_URL=postgresql://user:password@localhost:5432/taskpilot`
4. Зависимости: `pip install -r requirements.txt`
5. Проверка БД: `python test_db.py` (должно вывести `DB_OK: 1`).
6. Запуск бота: из корня проекта `python -m bot.main`.
7. Запуск backend и дашборда: из корня проекта `python -m backend.main` или `uvicorn backend.main:app --host 0.0.0.0 --port 8000`. Открой в браузере http://localhost:8000 — войди по коду из бота (команда `/link`).

---

## Что уже сделано

- **Бот**: создание задач (разовые и регулярные), «Сегодня», «Мои задачи», панель, кнопка «Поставить задачу» из панели, «Очистить чат» (удаление панели и новая), команда `/link` для кода входа на дашборд.
- **Backend**: FastAPI, API задач (GET/POST/DELETE), вход по коду (`POST /api/auth/code`). Опционально `API_KEY` в `.env` для защиты API.
- **Веб-дашборд**: одна страница — вход по коду, список задач, добавление, отметка «Выполнено».
- **БД**: таблицы `tasks` и `link_codes` (схема в `database/schema.sql`).

---

## Дальнейшие шаги (по желанию)

- **Регулярные задачи**: в БД хранится только флаг `is_recurring`; при желании добавить поля/JSON для правил повтора и таблицу инстансов.
- **Защита API**: задать `API_KEY` в `.env` и передавать заголовок `X-API-Key` при запросах к API (дашборд пока без ключа — добавить при необходимости).
- **Деплой на VPS**: один контейнер (Docker), одна команда `docker-compose up -d` — см. **[DEPLOY.md](DEPLOY.md)**.

---

## Структура проекта

```
taskpilot/
├── backend/     # FastAPI-приложение (API и веб-дашборд)
├── bot/         # Telegram-бот (aiogram)
├── config/      # Загрузка настроек из .env
├── database/    # Работа с PostgreSQL
└── web/         # Фронтенд дашборда (статичные файлы / шаблоны)
```
