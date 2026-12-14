import re
from dataclasses import dataclass, replace
from typing import Iterator, List, Optional, Tuple
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup, Tag
from protego import Protego

from ..base import BaseFetcher
from ..exceptions import APIConnectionError, WebSearchBlockedError
from ..models import StockImage
from ..pagination import _clamp_limit

_ORIGIN = "https://www.pexels.com"
_USER_AGENT = "StockFetcher"
_PAGE_PATH = re.compile(r"/(photo|video)/(?:[^/]+-)?([0-9]+)/?")
_NO_RESULTS = re.compile(r"\bno (?:matching )?(?:results|photos|videos)\b", re.I)


@dataclass(frozen=True)
class PexelsVideo:
    """A video listing with its Pexels page and any media exposed in the listing."""

    id: str
    url_page: str
    title: Optional[str] = None
    url_video: Optional[str] = None
    url_thumb: Optional[str] = None


def _https_url(value: Optional[str], *hosts: str) -> Optional[str]:
    if not value or "\\" in value or any(ord(char) < 32 for char in value):
        return None
    try:
        parts = urlsplit(urljoin(_ORIGIN, value))
        if (
            parts.scheme == "https"
            and parts.hostname in hosts
            and parts.port in (None, 443)
            and parts.username is None
        ):
            return parts._replace(fragment="").geturl()
    except ValueError:
        pass
    return None


def _cards(soup: BeautifulSoup, kind: str) -> Iterator[Tuple[str, str, Tag]]:
    for anchor in (soup.find("main") or soup).find_all("a", href=True):
        href = _https_url(anchor.get("href"), "www.pexels.com", "pexels.com")
        if href is None:
            continue
        path = urlsplit(href).path
        match = _PAGE_PATH.fullmatch(path)
        if match and match[1] == kind:
            yield match[2], _ORIGIN + path, anchor


def _image_url(card: Tag, photo_id: Optional[str] = None) -> Optional[str]:
    candidates = []
    for tag in card.find_all(["img", "source"]):
        for name in ("srcset", "data-srcset"):
            for entry in tag.get(name, "").split(","):
                parts = entry.split()
                if parts:
                    descriptor = parts[-1] if len(parts) == 2 else ""
                    rank = (
                        int(descriptor[:-1])
                        if re.fullmatch(r"[0-9]{1,6}w", descriptor)
                        else 0
                    )
                    candidates.append((rank, parts[0]))
        candidates.extend(
            (0, tag.get(name)) for name in ("data-src", "data-lazy-src", "src")
        )
    video = card.find("video")
    if video:
        candidates.append((0, video.get("poster")))

    for _, value in sorted(
        candidates, key=lambda candidate: candidate[0], reverse=True
    ):
        url = _https_url(value, "images.pexels.com")
        if url and (
            photo_id is None or urlsplit(url).path.startswith(f"/photos/{photo_id}/")
        ):
            return url
    return None


def _title(card: Tag) -> Optional[str]:
    image = card.find("img")
    return card.get("aria-label") or (image.get("alt") if image else None)


def _verify_results(soup: BeautifulSoup, count: int, kind: str) -> None:
    if count:
        return
    headings = (
        heading.get_text(" ", strip=True)
        for heading in soup.select("main h1, main h2, main [role=status]")
    )
    if not any(_NO_RESULTS.search(text) for text in headings):
        raise APIConnectionError(
            f"No recognizable Pexels {kind} results in the search HTML."
        )


class PexelsWebClient(BaseFetcher):
    """Search Pexels listings and parse previously obtained search HTML."""

    _cache_uses_api_key = False
    _pagination_max_limit = 80

    @property
    def name(self) -> str:
        """Identify the web backend for caching and rate-limit tracking."""
        return "pexels-web"

    @classmethod
    def parse_images(cls, html: str, limit: int = 15) -> List[StockImage]:
        """Read photo links and available image renditions from search HTML."""
        limit = _clamp_limit(limit, cls._pagination_max_limit)
        soup = BeautifulSoup(html, "html.parser")
        results = {}
        for media_id, page, card in _cards(soup, "photo"):
            if media_id in results:
                continue
            image_url = _image_url(card, media_id)
            if image_url:
                results[media_id] = StockImage(
                    id=media_id,
                    source="pexels",
                    url_page=page,
                    url_original=image_url,
                    url_thumb=image_url,
                    title=_title(card),
                )
            if len(results) >= limit:
                break
        _verify_results(soup, len(results), "photo")
        return list(results.values())

    @classmethod
    def parse_videos(cls, html: str, limit: int = 15) -> List[PexelsVideo]:
        """Read video links, optional clips, and optional posters from search HTML."""
        limit = _clamp_limit(limit, cls._pagination_max_limit)
        soup = BeautifulSoup(html, "html.parser")
        results = {}
        for media_id, page, card in _cards(soup, "video"):
            existing = results.get(media_id)
            if existing is None and len(results) >= limit:
                continue
            urls = (
                _https_url(tag.get("src") or tag.get("data-src"), "videos.pexels.com")
                for tag in card.select("video, video source")
            )
            clip = next((url for url in urls if url), None)
            if existing is None:
                results[media_id] = PexelsVideo(
                    media_id, page, _title(card), clip, _image_url(card)
                )
            else:
                results[media_id] = replace(
                    existing,
                    title=existing.title or _title(card),
                    url_video=existing.url_video or clip,
                    url_thumb=existing.url_thumb or _image_url(card),
                )
        _verify_results(soup, len(results), "video")
        return list(results.values())

    def _search_url(self, term: str, page: int, *, videos: bool = False) -> httpx.URL:
        path = "/search/videos/" if videos else "/search/"
        params = {"q": term}
        if page > 1:
            params["page"] = str(page)
        return httpx.URL(_ORIGIN + path, params=params)

    @staticmethod
    def _robots(response: httpx.Response) -> Protego:
        response.raise_for_status()
        if (
            not response.headers.get("content-type", "")
            .lower()
            .startswith("text/plain")
        ):
            raise APIConnectionError("Pexels robots.txt did not return plain text.")
        return Protego.parse(response.text)

    @staticmethod
    def _check_search_request(robots: Protego, request: httpx.Request) -> None:
        url = request.url
        if _https_url(str(url), "www.pexels.com") is None or not url.path.startswith(
            "/search/"
        ):
            raise APIConnectionError(
                "Pexels web search redirected outside its search pages."
            )
        if not robots.can_fetch(str(url), _USER_AGENT):
            raise WebSearchBlockedError(
                "Pexels robots.txt disallows this web search URL."
            )

    @staticmethod
    def _check_html(response: httpx.Response) -> httpx.Response:
        response.raise_for_status()
        content_type = (
            response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        )
        if content_type not in {"text/html", "application/xhtml+xml"}:
            raise APIConnectionError("Pexels web search did not return HTML.")
        return response

    def _fetch(self, url: httpx.URL) -> httpx.Response:
        try:
            with httpx.Client(
                headers={"User-Agent": _USER_AGENT}, timeout=30, max_redirects=3
            ) as client:
                robots = self._robots(
                    self._request_with_retry(client, "GET", _ORIGIN + "/robots.txt")
                )

                def check(request: httpx.Request) -> None:
                    self._check_search_request(robots, request)

                client.event_hooks["request"].append(check)
                return self._check_html(
                    self._request_with_retry(
                        client, "GET", str(url), follow_redirects=True
                    )
                )
        except httpx.HTTPError as exc:
            raise APIConnectionError(f"Pexels web search failed: {exc}") from exc

    async def _afetch(self, url: httpx.URL) -> httpx.Response:
        try:
            async with httpx.AsyncClient(
                headers={"User-Agent": _USER_AGENT}, timeout=30, max_redirects=3
            ) as client:
                robots = self._robots(
                    await self._arequest_with_retry(
                        client, "GET", _ORIGIN + "/robots.txt"
                    )
                )

                async def check(request: httpx.Request) -> None:
                    self._check_search_request(robots, request)

                client.event_hooks["request"].append(check)
                return self._check_html(
                    await self._arequest_with_retry(
                        client, "GET", str(url), follow_redirects=True
                    )
                )
        except httpx.HTTPError as exc:
            raise APIConnectionError(f"Pexels web search failed: {exc}") from exc

    def search(
        self, term: str, limit: int = 15, page: int = 1, cursor: Optional[str] = None
    ) -> List[StockImage]:
        """Fetch and cache photo results from an accessible Pexels search page."""
        term, _ = self.sanitize_search_params(term, limit)
        limit, page, _ = self._normalize_search_pagination(limit, page, cursor)
        cached = self._get_cached_results(term, limit, page=page)
        if cached is not None:
            return cached
        response = self._fetch(self._search_url(term, page))
        images = self.parse_images(response.text, limit)
        self._save_cached_results(term, limit, images, response.headers, page=page)
        return images

    async def asearch(
        self, term: str, limit: int = 15, page: int = 1, cursor: Optional[str] = None
    ) -> List[StockImage]:
        """Fetch and cache photo results asynchronously."""
        term, _ = self.sanitize_search_params(term, limit)
        limit, page, _ = self._normalize_search_pagination(limit, page, cursor)
        cached = self._get_cached_results(term, limit, page=page)
        if cached is not None:
            return cached
        response = await self._afetch(self._search_url(term, page))
        images = self.parse_images(response.text, limit)
        self._save_cached_results(term, limit, images, response.headers, page=page)
        return images

    def search_videos(
        self, term: str, limit: int = 15, page: int = 1, cursor: Optional[str] = None
    ) -> List[PexelsVideo]:
        """Fetch video listings from an accessible Pexels video search page."""
        term, _ = self.sanitize_search_params(term, limit)
        limit, page, _ = self._normalize_search_pagination(limit, page, cursor)
        response = self._fetch(self._search_url(term, page, videos=True))
        return self.parse_videos(response.text, limit)

    async def asearch_videos(
        self, term: str, limit: int = 15, page: int = 1, cursor: Optional[str] = None
    ) -> List[PexelsVideo]:
        """Fetch video listings asynchronously."""
        term, _ = self.sanitize_search_params(term, limit)
        limit, page, _ = self._normalize_search_pagination(limit, page, cursor)
        response = await self._afetch(self._search_url(term, page, videos=True))
        return self.parse_videos(response.text, limit)
