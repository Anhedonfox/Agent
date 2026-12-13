@echo off
chcp 65001 > nul
cd /d "%~dp0"

echo 🔧 Подготовка окружения Windows...

if not exist ".venv" (
    echo 📦 Создаю виртуальное окружение ^(.venv^)...
    python -m venv .venv
    if errorlevel 1 (
        echo ❌ Python не найден! Установите Python с python.org и поставьте галочку "Add Python to PATH".
        pause
        exit /b 1
    )
)

call .venv\Scripts\activate.bat

echo 📥 Проверка и установка зависимостей...
python -m pip install -q --upgrade pip
pip install -q -r requirements.txt

python launcher.py
pause