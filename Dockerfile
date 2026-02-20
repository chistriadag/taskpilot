# TaskPilot: бот + дашборд в одном образе
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY bot/ bot/
COPY backend/ backend/
COPY config/ config/
COPY database/ database/
COPY web/ web/
COPY run_all.py run_schema.py ./

# Переменные BOT_TOKEN, DATABASE_URL, API_PORT задаются при запуске (env или .env)
ENV API_HOST=0.0.0.0
ENV API_PORT=8000

EXPOSE 8000

CMD ["python", "run_all.py"]
