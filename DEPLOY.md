# Развёртывание TaskPilot (доступ с телефона и других устройств)

Бот и дашборд в одном контейнере. База — Supabase (или любой PostgreSQL).

---

## Вариант А: Render (без своего сервера, за пару минут)

1. Залей проект в **GitHub** (если ещё не залит).
2. Зайди на [render.com](https://render.com), зарегистрируйся (есть бесплатный план).
3. **Dashboard** → **New** → **Blueprint**.
4. Подключи репозиторий с TaskPilot (где есть `render.yaml` в корне).
5. Render создаст сервис. В нём открой **Environment** и вручную добавь:
   - **BOT_TOKEN** — токен от @BotFather
   - **DATABASE_URL** — строка подключения к Supabase (как в твоём `.env`)
6. Нажми **Deploy** (или деплой запустится сам).
7. После сборки вверху будет ссылка вида `https://taskpilot-xxx.onrender.com` — это твой дашборд. Открывай с телефона, вводи код из бота (`/link`), жми «Войти».

Таблицы в БД должны быть созданы (один раз с локального компа: `python run_schema.py` к той же `DATABASE_URL`).

---

## Вариант Б: Свой VPS (Docker)

### 1. Что нужно

- **VPS** с Linux (Ubuntu 22.04 или аналог), с доступом по SSH.
- **Docker и Docker Compose** на сервере.
- Уже настроенные **BOT_TOKEN** и **DATABASE_URL** (Supabase).

---

### 2. Установка Docker на VPS (один раз)

Подключись по SSH и выполни:

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
```

Выйди из SSH и зайди снова (чтобы применилась группа `docker`).

---

### 3. Развёртывание проекта

На сервере:

```bash
# Папка для приложения (любая)
mkdir -p ~/taskpilot && cd ~/taskpilot

# Клонируй репозиторий (или залей файлы через scp/rsync)
git clone <URL_ТВОЕГО_РЕПО> .
# Если без git — скопируй на сервер папку проекта со всеми файлами
```

Создай на сервере файл **`.env`** в той же папке, где лежит `docker-compose.yml`:

```bash
nano .env
```

Содержимое (подставь свои значения):

```
BOT_TOKEN=твой_токен_от_BotFather
DATABASE_URL=postgresql://postgres.xxx:ПАРОЛЬ@aws-0-xxx.pooler.supabase.com:5432/postgres
API_PORT=8000
```

Сохрани (в nano: Ctrl+O, Enter, Ctrl+X).

Таблицы в БД должны быть созданы. Если ещё не создавал — один раз с локальной машины выполни `python run_schema.py` к той же `DATABASE_URL`, или на сервере временно запусти контейнер с командой для схемы (см. ниже).

Запуск одной командой:

```bash
docker-compose up -d
```

Проверка:

```bash
docker-compose ps
docker-compose logs -f
```

После этого:
- **Бот** работает в Telegram.
- **Дашборд** доступен по адресу: **http://IP_ТВОЕГО_СЕРВЕРА:8000**

С телефона или другого компьютера открой в браузере `http://IP:8000`, введи код из бота (`/link`) и нажми «Войти».

---

### 4. Остановка и обновление

```bash
# Остановить
docker-compose down

# Обновить код и перезапустить
git pull   # или заново скопируй файлы
docker-compose up -d --build
```

---

### 5. (Опционально) Создать таблицы с сервера

Если нужно один раз применить схему БД из контейнера:

```bash
docker-compose run --rm app python run_schema.py
```

(В `.env` на сервере должен быть тот же `DATABASE_URL`.)

---

### 6. (Опционально) HTTPS и домен

Чтобы заходить по `https://твой-домен.ru` без предупреждений браузера:

1. Укажи на IP сервера DNS-запись домена (A-запись).
2. Установи nginx и certbot:
   ```bash
   sudo apt install nginx certbot python3-certbot-nginx
   sudo certbot --nginx -d твой-домен.ru
   ```
3. Настрой nginx как прокси на `http://127.0.0.1:8000` для дашборда (порт 8000 слушает контейнер).

Пример конфига nginx для дашборда (`/etc/nginx/sites-available/taskpilot`):

```nginx
server {
    server_name твой-домен.ru;
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

Включи сайт и перезапусти nginx:

```bash
sudo ln -s /etc/nginx/sites-available/taskpilot /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

После этого дашборд будет доступен по `https://твой-домен.ru`.

---

### Кратко

| Действие        | Команда                |
|-----------------|------------------------|
| Запустить всё   | `docker-compose up -d` |
| Логи            | `docker-compose logs -f` |
| Остановить      | `docker-compose down`  |
| Перезапустить   | `docker-compose up -d --build` |

Бот и дашборд работают в одном контейнере, перезапуск контейнера перезапускает оба.
