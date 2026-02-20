#!/bin/bash
# Однократная настройка на VPS. Запуск: bash deploy-vps.sh
# Нужно: Docker и Docker Compose установлены, ты в пустой папке или в папке с проектом.

set -e

echo "=== TaskPilot: настройка на VPS ==="

if [ ! -f "docker-compose.yml" ]; then
  echo "В этой папке нет docker-compose.yml."
  echo "Скопируй сюда папку проекта (или сделай git clone) и снова запусти скрипт."
  exit 1
fi

if [ ! -f ".env" ]; then
  echo ""
  echo "Создаю .env. Введи значения (можно вставить из локального .env):"
  read -p "BOT_TOKEN: " BOT_TOKEN
  read -p "DATABASE_URL: " DATABASE_URL
  echo "BOT_TOKEN=$BOT_TOKEN" > .env
  echo "DATABASE_URL=$DATABASE_URL" >> .env
  echo "API_PORT=8000" >> .env
  echo ".env создан."
else
  echo "Файл .env уже есть, пропускаю."
fi

echo ""
echo "Запускаю контейнер..."
docker-compose up -d --build

echo ""
echo "Готово. Дашборд: http://$(hostname -I 2>/dev/null | awk '{print $1}'):8000"
echo "Логи: docker-compose logs -f"
