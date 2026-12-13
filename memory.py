import json
from pathlib import Path

MEMORY_FILE = Path("memory.json")


class MemoryManager:
    def __init__(self, max_messages: int = 20):
        self.max_messages = max_messages
        data = self._load()
        self.facts: dict = data.get("facts", {})
        self.history: list = data.get("history", [])

    def _load(self) -> dict:
        if MEMORY_FILE.exists():
            try:
                content = json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
                # Совместимость, если файл был создан в старом формате списка
                if isinstance(content, list):
                    return {"facts": {}, "history": content}
                return content
            except json.JSONDecodeError:
                return {"facts": {}, "history": []}
        return {"facts": {}, "history": []}

    def save(self):
        trimmed_history = self.history[-self.max_messages :]
        payload = {
            "facts": self.facts,
            "history": trimmed_history,
        }
        MEMORY_FILE.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def add(self, role: str, content: str, **kwargs):
        entry = {"role": role, "content": content}
        entry.update(kwargs)
        self.history.append(entry)
        self.save()

    def remember_fact(self, key: str, value: str):
        """Сохраняет постоянный факт (не стирается при обычном сбросе истории)."""
        self.facts[key] = value
        self.save()

    def clear(self):
        """Очищает только историю диалога, оставляя постоянные факты."""
        self.history = []
        self.save()
