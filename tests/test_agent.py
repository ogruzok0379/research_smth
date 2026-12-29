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

    assert agent.model == "qwen2.5:14b"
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


def test_parse_tool_call_detects_search_after_preamble() -> None:
    agent = ResearchAgent()

    is_search, value = agent.parse_tool_call(
        "Нужно выполнить поиск. SEARCH: какая сегодня дата"
    )

    assert is_search is True
    assert value == "какая сегодня дата"


def test_parse_tool_call_detects_search_on_separate_line() -> None:
    agent = ResearchAgent()

    is_search, value = agent.parse_tool_call(
        "Подумаю, что нужно узнать.\nSEARCH: погода в Москве\nСпасибо"
    )

    assert is_search is True
    assert value == "погода в Москве"


def test_parse_tool_call_is_case_insensitive() -> None:
    agent = ResearchAgent()

    is_search, value = agent.parse_tool_call("search:   курс доллара")

    assert is_search is True
    assert value == "курс доллара"


def test_parse_tool_call_returns_false_for_empty_search() -> None:
    agent = ResearchAgent()
    text = "SEARCH:   "

    is_search, value = agent.parse_tool_call(text)

    assert is_search is False
    assert value == text


def test_run_always_searches_before_answering() -> None:
    search_tool = MagicMock()
    search_tool.search.return_value = [
        {
            "title": "soupsieve",
            "url": "https://pypi.org/project/soupsieve/",
            "snippet": "Last version: 2.1.1",
        }
    ]
    agent = ResearchAgent(search_tool=search_tool)
    with patch.object(
        agent,
        "call_ollama",
        return_value="Актуальная версия soupsieve — 2.1.1.",
    ) as call_ollama:
        answer = agent.run("Какая последняя версия soupsieve?")

    assert answer == "Актуальная версия soupsieve — 2.1.1."
    search_tool.search.assert_called_once_with("Какая последняя версия soupsieve?")
    call_ollama.assert_called_once()
    messages = call_ollama.call_args.args[0]
    assert any("2.1.1" in message["content"] for message in messages)


def test_run_does_not_search_for_regular_answer() -> None:
    search_tool = MagicMock()
    agent = ResearchAgent(search_tool=search_tool, always_search=False)
    with patch.object(agent, "call_ollama", return_value="Привет!") as call_ollama:
        answer = agent.run("Привет")

    assert answer == "Привет!"
    assert call_ollama.call_count == 1
    search_tool.search.assert_not_called()


def test_run_searches_once_and_returns_final_answer() -> None:
    search_tool = MagicMock()
    search_tool.search.return_value = [
        {"title": "Погода", "url": "https://example.com", "snippet": "Солнечно"}
    ]
    agent = ResearchAgent(search_tool=search_tool, always_search=False)
    with patch.object(
        agent,
        "call_ollama",
        side_effect=["SEARCH: погода в Москве", "Сегодня солнечно."],
    ) as call_ollama:
        answer = agent.run("Какая погода в Москве?")

    assert answer == "Сегодня солнечно."
    assert call_ollama.call_count == 2
    search_tool.search.assert_called_once_with("погода в Москве")


def test_run_does_not_repeat_search_after_limit() -> None:
    search_tool = MagicMock()
    search_tool.search.return_value = []
    agent = ResearchAgent(
        search_tool=search_tool, max_iterations=2, always_search=False
    )
    with patch.object(
        agent,
        "call_ollama",
        side_effect=["SEARCH: первый запрос", "SEARCH: второй запрос", "Финальный ответ"],
    ) as call_ollama:
        answer = agent.run("Вопрос")

    assert answer == "Финальный ответ"
    search_tool.search.assert_called_once_with("первый запрос")
    assert call_ollama.call_count == 3


def test_run_disables_search_when_flag_is_false() -> None:
    search_tool = MagicMock()
    agent = ResearchAgent(search_tool=search_tool, enable_search=False)
    with patch.object(agent, "call_ollama", return_value="Ответ без поиска") as call_ollama:
        answer = agent.run("Вопрос")

    assert answer == "Ответ без поиска"
    call_ollama.assert_called_once()
    search_tool.search.assert_not_called()


def test_run_searches_when_model_reports_uncertainty() -> None:
    search_tool = MagicMock()
    search_tool.search.return_value = [
        {"title": "Дата", "url": "https://example.com", "snippet": "29 декабря 2026"}
    ]
    agent = ResearchAgent(search_tool=search_tool, always_search=False)
    with patch.object(
        agent,
        "call_ollama",
        side_effect=["Я не знаю точную дату.", "Сегодня 29 декабря 2026 года."],
    ) as call_ollama:
        answer = agent.run("Какая сегодня дата?")

    assert answer == "Сегодня 29 декабря 2026 года."
    search_tool.search.assert_called_once_with("Какая сегодня дата?")
    assert call_ollama.call_count == 2


def test_run_searches_when_model_reports_uncertainty_in_english() -> None:
    search_tool = MagicMock()
    search_tool.search.return_value = [
        {"title": "Result", "url": "https://example.com", "snippet": "Details"}
    ]
    agent = ResearchAgent(search_tool=search_tool, always_search=False)
    with patch.object(
        agent,
        "call_ollama",
        side_effect=["I don't know the answer.", "Here is the answer from search."],
    ) as call_ollama:
        answer = agent.run("What is the latest version?")

    assert answer == "Here is the answer from search."
    search_tool.search.assert_called_once_with("What is the latest version?")
    assert call_ollama.call_count == 2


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
