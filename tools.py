from __future__ import annotations

import logging
from typing import TypedDict
from urllib.parse import parse_qs, unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

DUCKDUCKGO_HTML_URL = "https://html.duckduckgo.com/html/"
DEFAULT_TIMEOUT = 10.0
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)


class SearchResult(TypedDict):
    title: str
    url: str
    snippet: str


def _resolve_url(href: str) -> str:
    """Resolve DuckDuckGo redirect links to the target URL."""
    absolute = urljoin(DUCKDUCKGO_HTML_URL, href)
    parsed = urlparse(absolute)
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path.startswith("/l/"):
        target = parse_qs(parsed.query).get("uddg")
        if target:
            return unquote(target[0])
    return absolute


def _is_valid_result_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


class WebSearchTool:
    """Search the web via DuckDuckGo HTML and parse the results."""

    def __init__(
        self,
        timeout: float = DEFAULT_TIMEOUT,
        session: requests.Session | None = None,
    ) -> None:
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": DEFAULT_USER_AGENT})

    def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        """Return up to ``limit`` search results for ``query``."""
        if not query.strip() or limit <= 0:
            return []

        try:
            response = self.session.post(
                DUCKDUCKGO_HTML_URL,
                data={"q": query},
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.warning("DuckDuckGo search failed: %s", exc)
            return []

        return self._parse_results(response.text, limit)

    @staticmethod
    def _parse_results(html: str, limit: int) -> list[SearchResult]:
        soup = BeautifulSoup(html, "html.parser")
        results: list[SearchResult] = []
        seen_urls: set[str] = set()

        for block in soup.select(".result"):
            classes = block.get("class") or []
            if "result--ad" in classes:
                continue

            link = block.select_one("a.result__a")
            if link is None:
                continue

            href = link.get("href")
            if not isinstance(href, str):
                continue
            url = _resolve_url(href)
            title = link.get_text(" ", strip=True)
            if not title or not _is_valid_result_url(url) or url in seen_urls:
                continue

            snippet_el = block.select_one(".result__snippet")
            snippet = snippet_el.get_text(" ", strip=True) if snippet_el else ""

            seen_urls.add(url)
            results.append({"title": title, "url": url, "snippet": snippet})
            if len(results) >= limit:
                break

        return results
