"""Shared robots.txt, URL validation, and HTML response helpers for web fallbacks."""

import re
from typing import Callable, Iterable, List, Optional, Tuple
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup, Tag
from protego import Protego

from ..exceptions import APIConnectionError, WebSearchBlockedError

USER_AGENT = "StockFetcher"
_WIDTH_DESCRIPTOR = re.compile(r"([0-9]{1,6})w")
_DENSITY_DESCRIPTOR = re.compile(r"([0-9]+(?:\.[0-9]+)?)x")


def tag_str(tag: Tag, attr: str) -> Optional[str]:
    """Return a BeautifulSoup tag attribute when it is a plain string."""
    value = tag.get(attr)
    return value if isinstance(value, str) else None


def https_url(value: Optional[str], origin: str, *hosts: str) -> Optional[str]:
    """Return a normalized HTTPS URL on one of the allowed hosts, or None."""
    if not value or "\\" in value or any(ord(char) < 32 for char in value):
        return None
    try:
        parts = urlsplit(urljoin(origin, value))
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


def parse_robots(response: httpx.Response, provider_label: str) -> Protego:
    """Validate and parse a robots.txt response."""
    response.raise_for_status()
    if not response.headers.get("content-type", "").lower().startswith("text/plain"):
        raise APIConnectionError(
            f"{provider_label} robots.txt did not return plain text."
        )
    return Protego.parse(response.text)


def is_cloudflare_challenge(response: httpx.Response) -> bool:
    """Detect Cloudflare anti-bot challenge responses without attempting bypass."""
    if response.headers.get("cf-mitigated", "").lower() == "challenge":
        return True
    if response.status_code == 403:
        soup = BeautifulSoup(response.text, "html.parser")
        if soup.title and "just a moment" in soup.title.get_text().lower():
            return True
        for tag in soup.find_all(["script", "iframe"], src=True):
            try:
                if (
                    urlsplit(tag_str(tag, "src") or "").hostname
                    == "challenges.cloudflare.com"
                ):
                    return True
            except ValueError:
                continue
    return False


def check_html_response(
    response: httpx.Response, provider_label: str
) -> httpx.Response:
    """Verify an HTML search response and surface anti-bot challenges clearly."""
    if is_cloudflare_challenge(response):
        raise WebSearchBlockedError(
            f"{provider_label} web search is blocked by an anti-bot challenge."
        )
    response.raise_for_status()
    content_type = (
        response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    )
    if content_type not in {"text/html", "application/xhtml+xml"}:
        raise APIConnectionError(f"{provider_label} web search did not return HTML.")
    return response


def _descriptor_rank(descriptor: str) -> int:
    width_match = _WIDTH_DESCRIPTOR.fullmatch(descriptor)
    if width_match:
        return int(width_match.group(1))
    density_match = _DENSITY_DESCRIPTOR.fullmatch(descriptor)
    if density_match:
        return int(float(density_match.group(1)) * 1000)
    return 0


def best_srcset_urls(
    tags: Iterable[Tag],
    origin: str,
    *hosts: str,
    path_filter: Optional[Callable[[str], bool]] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """Return (best_original_url, thumb_url) from img/source tags on allowed hosts."""
    candidates: List[Tuple[int, str]] = []
    for tag in tags:
        for attr in ("srcset", "data-srcset", "data-lazy-srcset"):
            raw = tag_str(tag, attr)
            if not raw:
                continue
            for entry in raw.split(","):
                parts = entry.split()
                if not parts:
                    continue
                descriptor = parts[-1] if len(parts) >= 2 else ""
                candidates.append((_descriptor_rank(descriptor), parts[0]))
        for attr in ("data-src", "data-lazy-src", "data-lazy", "src"):
            val = tag_str(tag, attr)
            if val:
                candidates.append((0, val))

    valid: List[Tuple[int, str]] = []
    seen = set()
    for rank, raw_url in candidates:
        url = https_url(raw_url, origin, *hosts)
        if not url or url in seen:
            continue
        if path_filter is not None and not path_filter(urlsplit(url).path):
            continue
        seen.add(url)
        valid.append((rank, url))

    if not valid:
        return None, None

    by_desc = sorted(valid, key=lambda item: item[0], reverse=True)
    best = by_desc[0][1]

    ranked = [item for item in valid if item[0] >= 200]
    if ranked:
        thumb = min(ranked, key=lambda item: item[0])[1]
    else:
        thumb = by_desc[-1][1]
    return best, thumb
