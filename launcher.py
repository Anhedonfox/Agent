import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request


def get_vram_mb() -> int:
    """Узнает объем видеопамяти NVIDIA в мегабайтах."""
    try:
        output = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return int(output.strip().splitlines()[0])
    except Exception:
        return 0


def choose_model() -> str:
    """Подбирает модель под характеристики ПК."""
    vram = get_vram_mb()
    print(f"🔍 Видеопамять NVIDIA (VRAM): {vram} МБ")

    if vram >= 10000:
        return "qwen2.5:14b"
    elif vram >= 5500:
        return "qwen2.5:7b"
    else:
        print("⚠️ Мало VRAM или нет GPU NVIDIA — выбираю легкую модель (3B).")
        return "qwen2.5:3b"


def ensure_ollama_installed():
    """Проверяет Ollama и при необходимости устанавливает её автоматически."""
    if shutil.which("ollama"):
        return

    os_name = platform.system()
    print("⚙️ Ollama не найдена. Запускаю автоматическую установку...")

    if os_name == "Linux":
        subprocess.run("curl -fsSL https://ollama.com | sh", shell=True, check=True)
    elif os_name == "Windows":
        if shutil.which("winget"):
            subprocess.run(
                ["winget", "install", "-e", "--id", "Ollama.Ollama", "--accept-package-agreements", "--accept-source-agreements"],
                check=True,
            )
            print("✅ Ollama установлена! Перезапустите start.bat, чтобы обновились системные пути.")
            sys.exit(0)
        else:
            print("❌ Не удалось установить автоматически. Скачайте Ollama с https://ollama.com")
            sys.exit(1)


def ensure_ollama_running():
    """Проверяет, запущен ли локальный сервер Ollama, и поднимает его при необходимости."""
    try:
        urllib.request.urlopen("http://localhost:11434", timeout=2)
    except Exception:
        print("🔄 Запускаю фоновый сервер Ollama...")
        subprocess.Popen(
            ["ollama", "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        time.sleep(3)


def main():
    ensure_ollama_installed()
    ensure_ollama_running()

    model = choose_model()
    print(f"🎯 Выбрана модель: {model}")

    print("⏳ Проверка и загрузка модели (при повторном запуске займет 1 сек)...")
    subprocess.run(["ollama", "pull", model], check=True)

    env = os.environ.copy()
    env["AGENT_MODEL"] = model

    print(f"🚀 Запускаем ИИ-агента...\n" + "=" * 50)
    subprocess.run([sys.executable, "main.py"], env=env)


if __name__ == "__main__":
    main()
