from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

from tools import SearchResult, WebSearchTool

SYSTEM_PROMPT = (
    "Ты — исследователь, который отвечает на вопросы пользователя, "
    "используя знания и поиск в интернете. "
    "Если тебе не хватает информации, ты можешь выполнить поиск, "
    "ответив строго одной строкой в формате: SEARCH: поисковый запрос. "
    "После получения результатов поиска проанализируй их и дай итоговый ответ "
    "без команды SEARCH, если поиск больше не нужен."
)

DEFAULT_MODEL = "qwen2.5:14b"
DEFAULT_OLLAMA_URL = "http://localhost:11434/api/chat"
DEFAULT_OUTPUT_DIR = Path("research_notes")


class ResearchAgent:
    """CLI-агент, использующий локальную модель Ollama и WebSearchTool."""

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        search_tool: WebSearchTool | None = None,
        output_dir: Path | str = DEFAULT_OUTPUT_DIR,
        ollama_url: str = DEFAULT_OLLAMA_URL,
        timeout: float = 60.0,
        max_iterations: int = 2,
    ) -> None:
        self.model_name = model_name
        self.model = model_name
        self.search_tool = search_tool or WebSearchTool()
        self.output_dir = Path(output_dir)
        self.ollama_url = ollama_url
        self.timeout = timeout
        self.max_iterations = max_iterations
        self.history: list[dict[str, str]] = []

    def call_ollama(self, messages: list[dict[str, str]]) -> str:
        """Отправить сообщения в Ollama /api/chat и вернуть текст ответа."""
        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": messages,
            "stream": False,
        }
        response = requests.post(
            self.ollama_url,
            json=payload,
            timeout=self.timeout,
        )
        response.raise_for_status()
        data: Any = response.json()
        try:
            content: Any = data["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise RuntimeError("Некорректный ответ Ollama API") from exc
        return str(content)

    def parse_tool_call(self, response: str) -> tuple[bool, str]:
        """Распознать команду SEARCH: в ответе модели."""
        stripped = response.strip()
        if stripped.startswith("SEARCH:"):
            query = stripped[len("SEARCH:") :].strip()
            return True, query
        return False, response

    def _messages(self) -> list[dict[str, str]]:
        return [{"role": "system", "content": SYSTEM_PROMPT}, *self.history]

    @staticmethod
    def _format_search_results(query: str, results: list[SearchResult]) -> str:
        if not results:
            return f"Результаты поиска по запросу «{query}»: ничего не найдено."
        lines = [f"Результаты поиска по запросу «{query}»:"]
        for item in results:
            lines.append(f"- {item['title']}\n  URL: {item['url']}")
            if item.get("snippet"):
                lines.append(f"  {item['snippet']}")
        return "\n".join(lines)

    def run(self, user_input: str) -> str:
        """Основной цикл агента: модель ↔ поиск, не более max_iterations поисков."""
        self.history.append({"role": "user", "content": user_input})

        for _ in range(self.max_iterations):
            response = self.call_ollama(self._messages())
            is_search, value = self.parse_tool_call(response)
            if not is_search:
                self.history.append({"role": "assistant", "content": response})
                return response

            self.history.append({"role": "assistant", "content": response})
            results = self.search_tool.search(value)
            self.history.append(
                {"role": "user", "content": self._format_search_results(value, results)}
            )

        final_response = self.call_ollama(self._messages())
        self.history.append({"role": "assistant", "content": final_response})
        return final_response

    @staticmethod
    def _slugify(query: str) -> str:
        slug = query.lower().strip()
        slug = re.sub(r"[^\w\s-]", "", slug)
        slug = re.sub(r"[\s-]+", "_", slug).strip("_")
        return slug[:50] or "research"

    def save_research(self, query: str, answer: str) -> Path:
        """Сохранить результат исследования в research_notes/."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"{timestamp}_{self._slugify(query)}.md"
        path = self.output_dir / filename
        path.write_text(answer, encoding="utf-8")
        return path
