from tools import WebSearchTool


def test_search_returns_list_with_title_and_url() -> None:
    tool = WebSearchTool()
    results = tool.search("тест")

    assert isinstance(results, list)
    for result in results:
        assert "title" in result
        assert "url" in result
