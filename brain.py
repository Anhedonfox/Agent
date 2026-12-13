import json
import os
import re
from pathlib import Path
from executor import Executor
from memory import MemoryManager

try:
    from openai import OpenAI
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False


class Brain:

    def __init__(
        self,
        model_name: str | None = None,
        base_url: str = "http://localhost:11434/v1",
    ):
        self.model = model_name or os.getenv("AGENT_MODEL", "qwen2.5:7b")
        self.memory = MemoryManager(max_messages=20)
        self.executor = Executor()
        self.personality = self._load_personality()

        if HAS_OPENAI:
            self.client = OpenAI(base_url=base_url, api_key="ollama")
        else:
            self.client = None

    def _load_personality(self) -> str:
        """Загружает характер агента из файла personality.txt."""
        p_file = Path("personality.txt")
        if p_file.exists():
            return p_file.read_text(encoding="utf-8").strip()
        return "Ты — полезный локальный ИИ-агент. Отвечай кратко и по делу."

    def _build_system_prompt(self) -> str:
        """Собирает системный промпт из характера и постоянных фактов."""
        prompt = self.personality
        if self.memory.facts:
            facts_str = json.dumps(self.memory.facts, ensure_ascii=False)
            prompt += f"\n\nПостоянные факты о пользователе и системе: {facts_str}"
        return prompt

    @staticmethod
    def _extract_text_tool_call(text: str) -> tuple[str, dict] | None:
        """Ищет JSON-вызов инструмента в обычном тексте ответа модели."""
        match = re.search(
            r'\{[^{}]*"name"\s*:\s*"([^"]+)"[^{}]*"arguments"\s*:\s*(\{.*?\})\s*\}',
            text,
            re.DOTALL,
        )
        if not match:
            return None

        func_name = match.group(1)
        try:
            func_args = json.loads(match.group(2))
        except json.JSONDecodeError:
            func_args = {}
        return func_name, func_args

    def think(self, user_input: str) -> str:
        """Главный цикл принятия решений с защитой от зацикливания."""
        self.memory.add("user", user_input)

        if not self.client:
            return self._mock_think(user_input)

        max_steps = 10
        step = 0

        try:
            while step < max_steps:
                step += 1
                messages = [
                    {"role": "system", "content": self._build_system_prompt()}
                ] + self.memory.history

                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=self.executor.get_schemas(),
                    temperature=0.3,
                )
                msg = response.choices[0].message

                # 1. Стандартный вызов инструмента через API (tool_calls)
                if msg.tool_calls:
                    tool_calls_data = [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in msg.tool_calls
                    ]
                    self.memory.add(
                        "assistant",
                        msg.content or "",
                        tool_calls=tool_calls_data,
                    )

                    for tc in msg.tool_calls:
                        func_name = tc.function.name
                        try:
                            func_args = json.loads(tc.function.arguments)
                        except json.JSONDecodeError:
                            func_args = {}

                        print(f"⚙️ [Исполнитель]: {func_name}({func_args})")
                        result = self.executor.execute(func_name, func_args)
                        self.memory.add("tool", result, tool_call_id=tc.id)

                # 2. Обработка текстового ответа или резервный перехват JSON из текста
                else:
                    reply = msg.content or ""
                    parsed_tool = self._extract_text_tool_call(reply)

                    if parsed_tool:
                        func_name, func_args = parsed_tool
                        print(
                            f"⚙️ [Исполнитель (текст)]: {func_name}({func_args})"
                        )
                        result = self.executor.execute(func_name, func_args)

                        self.memory.add("assistant", reply)
                        self.memory.add(
                            "user",
                            f"Результат инструмента {func_name}: {result}\nСформулируй финальный ответ пользователю на основе этих данных.",
                        )
                        continue

                    self.memory.add("assistant", reply)
                    return reply

            return "⚠️ Достигнут лимит шагов (10). Я остановился, чтобы не зациклиться."

        except Exception as e:
            return (
                f"⚠️ Ошибка связи с локальной моделью ({self.model}). "
                f"Убедитесь, что Ollama запущена.\nДетали: {e}"
            )

    def _mock_think(self, user_input: str) -> str:
        """Тестовый режим без Ollama."""
        if "система" in user_input.lower():
            print("⚙️ [Исполнитель (тест)]: get_system_info()")
            result = self.executor.execute("get_system_info", {})
            self.memory.add("tool", result, tool_call_id="mock_1")
            reply = f"[Тест без Ollama] Данные о системе: {result}"
        else:
            reply = (
                f"[Тест без Ollama] Сохранено в memory.json. "
                f"Установите библиотеку 'openai' для работы с моделью."
            )
        self.memory.add("assistant", reply)
        return reply
