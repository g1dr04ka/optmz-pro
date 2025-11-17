#!/bin/bash
# Скрипт для запуска бота на Space Web

cd ~/public_html || cd ~/pvpnext123

# Активируем виртуальное окружение если есть
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Запускаем бота
python3 bot.py

