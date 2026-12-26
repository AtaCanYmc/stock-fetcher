import re
from typing import Dict, Iterator, List, Optional, Tuple
from urllib.parse import quote, urlsplit

import httpx
from bs4 import BeautifulSoup, Tag
from protego import Protego

from ..exceptions import APIConnectionError, WebSearchBlockedError
from ..models import StockImage
from ..pagination import _clamp_limit
from ..provider import ProviderClient, SearchPage, SearchRequest
from ._web import (
    USER_AGENT,
    best_srcset_urls,
    check_html_response,
    https_url,
    parse_robots,
    tag_str,
)

_ORIGIN = "https://pixabay.com"
_HOSTS = ("pixabay.com", "www.pixabay.com")
_IMAGE_HOSTS = ("cdn.pixabay.com", "pixabay.com")
_PHOTO_PATH = re.compile(r"/(?:[a-z]{2}/)?photos/(?:[^/]+-)?([0-9]+)/?")
_NO_RESULTS = re.compile(
    r"\b(?:no (?:matching )?(?:results|photos|images)|couldn't find)\b", re.I
)


def _cards(soup: BeautifulSoup) -> Iterator[Tuple[str, str, Tag]]:
    root = soup.find("main") or soup
    for anchor in root.find_all("a", href=True):
        href = https_url(tag_str(anchor, "href"), _ORIGIN, *_HOSTS)
        if href is None:
            continue
        path = urlsplit(href).path
        match = _PHOTO_PATH.fullmatch(path)
        if match:
            yield match.group(1), _ORIGIN + path, anchor


def _valid_image_path(path: str) -> bool:
    lower = path.lower()
    if lower.startswith("/static/") or lower.endswith("blank.gif"):
        return False
    return True


def _title(card: Tag) -> Optional[str]:
    image = card.find("img")
    return (
        tag_str(card, "aria-label")
        or tag_str(card, "title")
        or (tag_str(image, "alt") if image else None)
    )


def _verify_results(soup: BeautifulSoup, count: int) -> None:
    if count:
        return
    headings = (
        heading.get_text(" ", strip=True)
        for heading in soup.select("main h1, main h2, main [role=status], h1, h2")
    )
    if not any(_NO_RESULTS.search(text) for text in headings):
        raise APIConnectionError(
            "No recognizable Pixabay photo results in the search HTML."
        )


class PixabayWebClient(ProviderClient):
    """Search Pixabay listings and parse previously obtained search HTML."""

    _cache_uses_api_key = False
    _pagination_max_limit = 100

    name = "pixabay-web"
    access_mode = "HTML Scraper"

    @classmethod
    def parse_images(cls, html: str, limit: int = 15) -> List[StockImage]:
        """Read photo links and available image renditions from Pixabay search HTML."""
        limit = _clamp_limit(limit, cls._pagination_max_limit)
        soup = BeautifulSoup(html, "html.parser")
        results: Dict[str, StockImage] = {}

        for media_id, page, card in _cards(soup):
            if media_id in results:
                continue
            url_original, url_thumb = best_srcset_urls(
                card.find_all(["img", "source"]),
                _ORIGIN,
                *_IMAGE_HOSTS,
                path_filter=_valid_image_path,
            )
            if url_original:
                results[media_id] = StockImage(
                    id=media_id,
                    source="pixabay",
                    url_page=page,
                    url_original=url_original,
                    url_thumb=url_thumb or url_original,
                    title=_title(card),
                    license="Pixabay Content License",
                    license_url="https://pixabay.com/service/license-summary/",
                )
            if len(results) >= limit:
                break

        _verify_results(soup, len(results))
        return list(results.values())

    def _search_url(self, term: str, page: int) -> httpx.URL:
        encoded = quote(term.strip(), safe="")
        params = {"pagi": str(page)} if page > 1 else None
        return httpx.URL(f"{_ORIGIN}/images/search/{encoded}/", params=params)

    @staticmethod
    def _check_search_request(robots: Protego, request: httpx.Request) -> None:
        url = request.url
        if https_url(str(url), _ORIGIN, *_HOSTS) is None or not url.path.startswith(
            "/images/search/"
        ):
            raise APIConnectionError(
                "Pixabay web search redirected outside its search pages."
            )
        if not robots.can_fetch(str(url), USER_AGENT):
            raise WebSearchBlockedError(
                "Pixabay robots.txt disallows this web search URL."
            )

    def _fetch(self, url: httpx.URL) -> httpx.Response:
        try:
            with httpx.Client(
                headers={"User-Agent": USER_AGENT}, timeout=30, max_redirects=3
            ) as client:
                robots = parse_robots(
                    self._request_with_retry(client, "GET", _ORIGIN + "/robots.txt"),
                    "Pixabay",
                )

                def check(request: httpx.Request) -> None:
                    self._check_search_request(robots, request)

                client.event_hooks["request"].append(check)
                return check_html_response(
                    self._request_with_retry(
                        client, "GET", str(url), follow_redirects=True
                    ),
                    "Pixabay",
                )
        except httpx.HTTPError as exc:
            raise APIConnectionError(
                f"Pixabay web search failed: {self._mask_error(exc)}"
            ) from exc

    async def _afetch(self, url: httpx.URL) -> httpx.Response:
        try:
            async with httpx.AsyncClient(
                headers={"User-Agent": USER_AGENT}, timeout=30, max_redirects=3
            ) as client:
                robots = parse_robots(
                    await self._arequest_with_retry(
                        client, "GET", _ORIGIN + "/robots.txt"
                    ),
                    "Pixabay",
                )

                async def check(request: httpx.Request) -> None:
                    self._check_search_request(robots, request)

                client.event_hooks["request"].append(check)
                return check_html_response(
                    await self._arequest_with_retry(
                        client, "GET", str(url), follow_redirects=True
                    ),
                    "Pixabay",
                )
        except httpx.HTTPError as exc:
            raise APIConnectionError(
                f"Pixabay web search failed: {self._mask_error(exc)}"
            ) from exc

    def fetch_page(self, query: SearchRequest) -> SearchPage:
        """Fetch and parse a Pixabay photo listing."""
        response = self._fetch(self._search_url(query.term, query.page))
        return SearchPage(
            self.parse_images(response.text, query.limit), response.headers
        )

    async def afetch_page(self, query: SearchRequest) -> SearchPage:
        """Fetch and parse a Pixabay photo listing asynchronously."""
        response = await self._afetch(self._search_url(query.term, query.page))
        return SearchPage(
            self.parse_images(response.text, query.limit), response.headers
        )
