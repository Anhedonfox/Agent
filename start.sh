#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

echo "🔧 Подготовка окружения Linux..."

if [ ! -d ".venv" ]; then
    echo "📦 Создаю виртуальное окружение (.venv)..."
    python3 -m venv .venv
fi

source .venv/bin/activate

echo "📥 Проверка и установка зависимостей..."
pip install -q --upgrade pip
pip install -q -r requirements.txt

python3 launcher.py