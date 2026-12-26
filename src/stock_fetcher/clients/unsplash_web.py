import re
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote, urljoin, urlsplit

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

_ORIGIN = "https://unsplash.com"
_HOSTS = ("unsplash.com", "www.unsplash.com")
_PHOTO_PAGE_PATH = re.compile(r"/photos/([^/]+)/?")
_DOWNLOAD_PATH = re.compile(r"/photos/([A-Za-z0-9_-]+)/download/?")
_AUTHOR_PATH = re.compile(r"/@([^/?#]+)/?")
_ID_SUFFIX = re.compile(r".*-([A-Za-z0-9_-]{11})$")
_NO_RESULTS = re.compile(r"\bno (?:matching )?(?:results|photos)\b", re.I)


def _is_plus_figure(container: Tag) -> bool:
    for tag in container.find_all(["img", "source"]):
        candidates: List[str] = []
        for attr in ("srcset", "data-srcset"):
            raw = tag_str(tag, attr) or ""
            for entry in raw.split(","):
                parts = entry.split()
                if parts:
                    candidates.append(parts[0])
        for attr in ("src", "data-src"):
            val = tag_str(tag, attr)
            if val:
                candidates.append(val)
        for candidate in candidates:
            try:
                parsed = urlsplit(urljoin(_ORIGIN, candidate))
            except ValueError:
                continue
            if parsed.hostname == "plus.unsplash.com" or parsed.path.startswith(
                "/premium_photo-"
            ):
                return True
    return False


def _extract_photo_links(
    container: Tag,
) -> Tuple[Optional[str], Optional[str], Optional[Tag]]:
    page_url: Optional[str] = None
    page_anchor: Optional[Tag] = None
    download_id: Optional[str] = None

    for anchor in container.find_all("a", href=True):
        href = https_url(tag_str(anchor, "href"), _ORIGIN, *_HOSTS)
        if href is None:
            continue
        path = urlsplit(href).path
        dl_match = _DOWNLOAD_PATH.fullmatch(path)
        if dl_match:
            download_id = dl_match.group(1)
            continue
        if page_url is None:
            page_match = _PHOTO_PAGE_PATH.fullmatch(path)
            if page_match:
                page_url = _ORIGIN + path.rstrip("/")
                page_anchor = anchor

    return page_url, download_id, page_anchor


def _extract_photo_id(page_url: str, download_id: Optional[str]) -> str:
    if download_id:
        return download_id
    slug = urlsplit(page_url).path.rstrip("/").rsplit("/", 1)[-1]
    suffix_match = _ID_SUFFIX.fullmatch(slug)
    if suffix_match:
        return suffix_match.group(1)
    return slug


def _extract_author(container: Tag) -> Optional[str]:
    for anchor in container.find_all("a", href=True):
        href = https_url(tag_str(anchor, "href"), _ORIGIN, *_HOSTS)
        if href is None:
            continue
        match = _AUTHOR_PATH.fullmatch(urlsplit(href).path)
        if match:
            text = anchor.get_text(" ", strip=True)
            return text or match.group(1)
    return None


def _extract_title(container: Tag, page_anchor: Optional[Tag]) -> Optional[str]:
    for img in container.find_all("img"):
        if (
            best_srcset_urls(
                [img],
                _ORIGIN,
                "images.unsplash.com",
                path_filter=lambda path: path.startswith("/photo-"),
            )[0]
            is not None
        ):
            alt = (tag_str(img, "alt") or "").strip()
            if alt:
                return alt
    if page_anchor is not None:
        label = (
            tag_str(page_anchor, "title") or tag_str(page_anchor, "aria-label") or ""
        ).strip()
        if label:
            return label
    return None


def _verify_results(soup: BeautifulSoup, count: int) -> None:
    if count:
        return
    nav_photos = soup.select_one('[data-testid="search-nav-link-photos"]')
    if nav_photos is not None and re.search(
        r"\b0\b", nav_photos.get_text(" ", strip=True)
    ):
        return
    headings = (
        heading.get_text(" ", strip=True)
        for heading in soup.select("main h1, main h2, main [role=status], h1, h2")
    )
    if not any(_NO_RESULTS.search(text) for text in headings):
        raise APIConnectionError(
            "No recognizable Unsplash photo results in the search HTML."
        )


class UnsplashWebClient(ProviderClient):
    """Search free Unsplash listings via robots.txt-compliant SSR HTML."""

    _cache_uses_api_key = False
    _pagination_max_limit = 20

    name = "unsplash-web"
    access_mode = "HTML Scraper"

    @classmethod
    def parse_images(cls, html: str, limit: int = 15) -> List[StockImage]:
        """Extract free Unsplash photos from search HTML, excluding Unsplash+ items."""
        limit = _clamp_limit(limit, cls._pagination_max_limit)
        soup = BeautifulSoup(html, "html.parser")
        root = soup.find("main") or soup
        containers = root.find_all("figure")
        if not containers:
            containers = root.find_all("a", href=True)

        results: Dict[str, StockImage] = {}
        has_exact_id: Dict[str, bool] = {}

        for container in containers:
            if _is_plus_figure(container):
                continue
            page_url, download_id, page_anchor = _extract_photo_links(container)
            if page_url is None:
                continue
            if page_url not in results and len(results) >= limit:
                continue

            img_tags = container.find_all(["img", "source"])
            url_original, url_thumb = best_srcset_urls(
                img_tags,
                _ORIGIN,
                "images.unsplash.com",
                path_filter=lambda path: path.startswith("/photo-"),
            )
            if url_original is None:
                continue

            photo_id = _extract_photo_id(page_url, download_id)
            title = _extract_title(container, page_anchor)
            author = _extract_author(container)

            existing = results.get(page_url)
            if existing is None:
                results[page_url] = StockImage(
                    id=photo_id,
                    source="unsplash",
                    url_page=page_url,
                    url_original=url_original,
                    url_thumb=url_thumb or url_original,
                    title=title,
                    author=author,
                    license="Unsplash License",
                    license_url="https://unsplash.com/license",
                    attribution=f"Photo by {author} on Unsplash" if author else None,
                )
                has_exact_id[page_url] = download_id is not None
            else:
                updated_id = (
                    download_id
                    if download_id is not None and not has_exact_id.get(page_url)
                    else existing.id
                )
                if download_id is not None:
                    has_exact_id[page_url] = True
                merged_author = existing.author or author
                results[page_url] = StockImage(
                    id=updated_id,
                    source="unsplash",
                    url_page=existing.url_page,
                    url_original=existing.url_original or url_original,
                    url_thumb=existing.url_thumb or url_thumb or url_original,
                    title=existing.title or title,
                    author=merged_author,
                    license="Unsplash License",
                    license_url="https://unsplash.com/license",
                    attribution=(
                        f"Photo by {merged_author} on Unsplash"
                        if merged_author
                        else None
                    ),
                )

        _verify_results(soup, len(results))
        return list(results.values())

    def _search_url(self, term: str) -> httpx.URL:
        slug = re.sub(r"\s+", "-", term.strip())
        encoded = quote(slug, safe="-_~")
        return httpx.URL(f"{_ORIGIN}/s/photos/{encoded}", params={"license": "free"})

    @staticmethod
    def _check_search_request(robots: Protego, request: httpx.Request) -> None:
        url = request.url
        if https_url(str(url), _ORIGIN, *_HOSTS) is None or not url.path.startswith(
            "/s/photos/"
        ):
            raise APIConnectionError(
                "Unsplash web search redirected outside its search pages."
            )
        if not robots.can_fetch(str(url), USER_AGENT):
            raise WebSearchBlockedError(
                "Unsplash robots.txt disallows this web search URL."
            )

    def _fetch(self, url: httpx.URL) -> httpx.Response:
        try:
            with httpx.Client(
                headers={"User-Agent": USER_AGENT}, timeout=30, max_redirects=3
            ) as client:
                robots = parse_robots(
                    self._request_with_retry(client, "GET", _ORIGIN + "/robots.txt"),
                    "Unsplash",
                )

                def check(request: httpx.Request) -> None:
                    self._check_search_request(robots, request)

                client.event_hooks["request"].append(check)
                return check_html_response(
                    self._request_with_retry(
                        client, "GET", str(url), follow_redirects=True
                    ),
                    "Unsplash",
                )
        except httpx.HTTPError as exc:
            raise APIConnectionError(
                f"Unsplash web search failed: {self._mask_error(exc)}"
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
                    "Unsplash",
                )

                async def check(request: httpx.Request) -> None:
                    self._check_search_request(robots, request)

                client.event_hooks["request"].append(check)
                return check_html_response(
                    await self._arequest_with_retry(
                        client, "GET", str(url), follow_redirects=True
                    ),
                    "Unsplash",
                )
        except httpx.HTTPError as exc:
            raise APIConnectionError(
                f"Unsplash web search failed: {self._mask_error(exc)}"
            ) from exc

    def fetch_page(self, query: SearchRequest) -> SearchPage:
        """Fetch and parse a free Unsplash photo listing."""
        response = self._fetch(self._search_url(query.term))
        return SearchPage(
            self.parse_images(response.text, query.limit), response.headers
        )

    async def afetch_page(self, query: SearchRequest) -> SearchPage:
        """Fetch and parse a free Unsplash photo listing asynchronously."""
        response = await self._afetch(self._search_url(query.term))
        return SearchPage(
            self.parse_images(response.text, query.limit), response.headers
        )
