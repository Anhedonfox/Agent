import os
import sys
from brain import Brain


def main():
    # Настраиваем корректный вывод русских символов в консоли Windows
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")

    selected_model = os.getenv("AGENT_MODEL", "qwen2.5:7b")
    agent = Brain(model_name=selected_model)

    mode_status = "Ollama API" if agent.client else "Тестовый режим (библиотека openai не найдена)"
    print("=" * 50)
    print(f"🤖 ИИ-агент запущен | Модель: {agent.model}")
    print(f"🔌 Режим работы: {mode_status}")
    print("Команды: 'выход' — завершить, 'сброс' — очистить memory.json")
    print("=" * 50 + "\n")

    while True:
        try:
            user_text = input("Вы: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nЗавершение работы...")
            break

        if not user_text:
            continue

        cmd = user_text.lower()
        if cmd in ("выход", "exit", "quit"):
            print("До связи!")
            break

        if cmd in ("сброс", "clear"):
            agent.memory.clear()
            print("🧹 Память (memory.json) очищена.\n")
            continue

        answer = agent.think(user_text)
        print(f"\nАгент: {answer}\n")


if __name__ == "__main__":
    main()
