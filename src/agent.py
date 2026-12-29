from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

from tools import SearchResult, WebSearchTool

SYSTEM_PROMPT = (
    "Ты — исследователь, который отвечает на вопросы пользователя, "
    "используя свои знания и при необходимости поиск в интернете.\n"
    "Правила:\n"
    "1. Отвечай напрямую, без поиска, только на приветствия, благодарности, "
    "small talk и вопросы, в ответе на которые ты полностью уверен (например, "
    "базовые знания и программирование).\n"
    "2. Обязательно используй поиск, если нужны свежие или неизвестные тебе "
    "факты (новости, погода, курсы, события, точные даты), если ты не уверен "
    "в ответе или пользователь просит найти информацию в интернете. Лучше "
    "выполнить поиск, чем выдумать факт.\n"
    "3. Если нужен поиск, ответ должен состоять ТОЛЬКО из одной строки "
    "формата: SEARCH: поисковый запрос. Не добавляй пояснений, рассуждений "
    "или текста до и после этой строки.\n"
    "4. После получения результатов поиска проанализируй их и дай итоговый "
    "ответ без команды SEARCH.\n"
    "5. Если ты собираешься ответить «я не знаю», «не могу ответить» или "
    "«мои знания ограничены», сначала выполни поиск.\n"
    "6. Если в истории уже есть результаты поиска, обязательно опирайся на "
    "них как на актуальный источник информации и не противоречь им."
)

SEARCH_RE = re.compile(r"\bSEARCH\s*:\s*([^\n]+)", re.IGNORECASE)

UNCERTAINTY_MARKERS = (
    "не знаю",
    "не уверен",
    "не уверена",
    "не имею информации",
    "не имею доступа",
    "нет информации",
    "нет данных",
    "не располагаю",
    "не могу ответить",
    "не могу дать",
    "не могу проверить",
    "не могу найти",
    "мои знания",
    "знания ограничены",
    "ограничен знаниями",
    "не обладаю информацией",
    "у меня нет данных",
    "i don't know",
    "i do not know",
    "i'm not sure",
    "i am not sure",
    "i don't have",
    "i do not have",
    "i cannot answer",
    "cannot access",
    "no access to",
    "my knowledge",
    "as an ai",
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
        enable_search: bool = True,
        max_searches: int = 1,
        always_search: bool = True,
    ) -> None:
        self.model_name = model_name
        self.model = model_name
        self.search_tool = search_tool or WebSearchTool()
        self.output_dir = Path(output_dir)
        self.ollama_url = ollama_url
        self.timeout = timeout
        self.max_iterations = max_iterations
        self.enable_search = enable_search
        self.max_searches = max_searches
        self.always_search = always_search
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
        """Распознать команду SEARCH: в любом месте ответа модели."""
        match = SEARCH_RE.search(response)
        if match is None:
            return False, response
        query = match.group(1).strip().strip("\"'`").strip()
        if not query:
            return False, response
        return True, query

    def _messages(self) -> list[dict[str, str]]:
        return [{"role": "system", "content": SYSTEM_PROMPT}, *self.history]

    @staticmethod
    def _looks_uncertain(response: str) -> bool:
        lowered = response.lower()
        return any(marker in lowered for marker in UNCERTAINTY_MARKERS)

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
        """Основной цикл агента: модель ↔ поиск с ограничением числа поисков."""
        self.history.append({"role": "user", "content": user_input})

        if not self.enable_search:
            response = self.call_ollama(self._messages())
            self.history.append({"role": "assistant", "content": response})
            return response

        search_count = 0
        if self.always_search and self.max_searches > 0:
            search_count = 1
            results = self.search_tool.search(user_input)
            self.history.append(
                {
                    "role": "user",
                    "content": self._format_search_results(user_input, results),
                }
            )

        for _ in range(self.max_iterations):
            response = self.call_ollama(self._messages())
            is_search, query = self.parse_tool_call(response)
            uncertain = not is_search and self._looks_uncertain(response)
            if not is_search and not uncertain:
                self.history.append({"role": "assistant", "content": response})
                return response

            if search_count >= self.max_searches:
                self.history.append({"role": "assistant", "content": response})
                self.history.append(
                    {
                        "role": "user",
                        "content": (
                            "Лимит поисков исчерпан. Ответь на вопрос, "
                            "используя уже полученные результаты, без команды SEARCH."
                        ),
                    }
                )
                break

            search_count += 1
            self.history.append({"role": "assistant", "content": response})
            if is_search:
                search_query = query
            else:
                search_query = user_input
                self.history.append(
                    {
                        "role": "user",
                        "content": (
                            "Ты не уверен в ответе. Выполни поиск по запросу "
                            "пользователя и ответь, опираясь на результаты."
                        ),
                    }
                )
            results = self.search_tool.search(search_query)
            self.history.append(
                {
                    "role": "user",
                    "content": self._format_search_results(search_query, results),
                }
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
