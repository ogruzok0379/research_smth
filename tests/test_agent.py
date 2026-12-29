import re
from collections.abc import Generator
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from agent import ResearchAgent


@pytest.fixture(autouse=True)
def mock_ollama() -> Generator[MagicMock, None, None]:
    with patch("requests.post") as mock_post:
        yield mock_post


def test_agent_initialization(mock_ollama: MagicMock) -> None:
    agent = ResearchAgent()

    assert agent.model == "qwen2.5:7b"
    mock_ollama.assert_not_called()


def test_parse_tool_call_detects_search() -> None:
    agent = ResearchAgent()

    is_search, value = agent.parse_tool_call("SEARCH: какой-то запрос")

    assert is_search is True
    assert value == "какой-то запрос"


def test_parse_tool_call_returns_false_for_regular_text() -> None:
    agent = ResearchAgent()
    text = "Это обычный ответ модели без команды поиска."

    is_search, value = agent.parse_tool_call(text)

    assert is_search is False
    assert value == text


def test_save_research_creates_markdown_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    agent = ResearchAgent()
    query = "Python asyncio"
    content = "# Отчёт\n\nТекст исследования."

    path = agent.save_research(query, content)

    assert path.exists()
    assert path.parent.name == "research_notes"
    assert path.suffix == ".md"
    assert re.fullmatch(
        r"\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}_python_asyncio\.md", path.name
    )
    assert path.read_text(encoding="utf-8") == content
