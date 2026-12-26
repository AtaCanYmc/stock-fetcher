import re
from typing import Any, Dict, List, Optional, Tuple

import httpx

from ..cache import BaseCache
from ..exceptions import APIConnectionError
from ..models import StockImage
from ..provider import HTTPProviderClient, SearchRequest


def _strip_html(text: Optional[str]) -> str:
    """Remove HTML tags from metadata strings."""
    if not text:
        return ""
    clean = re.sub(r"<[^>]+>", "", text)
    return " ".join(clean.split())


class WikimediaClient(HTTPProviderClient):
    """Client for fetching public domain and Creative Commons media from Wikimedia Commons."""

    name = "wikimedia"
    display_name = "Wikimedia Commons"
    access_mode = "MediaWiki API"

    _cache_uses_api_key = False
    _pagination_uses_offset = True

    def __init__(self, api_key: str = "", cache: Optional[BaseCache] = None):
        super().__init__(api_key=api_key, cache=cache)
        from .. import __version__

        self.base_url = "https://commons.wikimedia.org/w/api.php"
        self.headers = {
            "User-Agent": f"stock-fetcher/{__version__} (https://github.com/AtaCanYmc/stock-fetcher)"
        }

    def should_retry_response(self, response: httpx.Response) -> bool:
        """Retry MediaWiki HTTP 200 responses reporting transient CirrusSearch overload."""
        if response.status_code != 200:
            return False
        try:
            data = response.json()
        except ValueError:
            return False
        if not isinstance(data, dict):
            return False
        error = data.get("error")
        return (
            isinstance(error, dict)
            and error.get("code") == "cirrussearch-too-busy-error"
        )

    def _parse_payload(self, data: Dict[str, Any]) -> List[StockImage]:
        if "error" in data:
            err_info = data["error"].get("info", "Unknown Wikimedia error")
            raise APIConnectionError(f"Wikimedia API error: {err_info}")

        results: List[StockImage] = []
        pages = data.get("query", {}).get("pages", [])

        def _page_sort_key(item: Tuple[int, Dict[str, Any]]) -> Tuple[int, int, int]:
            pos, page = item
            idx = page.get("index")
            if isinstance(idx, int) and not isinstance(idx, bool):
                return (0, idx, pos)
            return (1, 0, pos)

        ordered_pages = [
            page for _, page in sorted(enumerate(pages), key=_page_sort_key)
        ]
        for page in ordered_pages:
            # Skip missing pages
            if page.get("missing"):
                continue

            image_infos = page.get("imageinfo", [])
            if not image_infos:
                continue

            info = image_infos[0]
            extmeta = info.get("extmetadata", {})

            # Clean File: prefix from title
            raw_title = page.get("title", "")
            clean_title = re.sub(r"^File:", "", raw_title, flags=re.IGNORECASE).strip()

            author = _strip_html(extmeta.get("Artist", {}).get("value"))
            license_name = extmeta.get("LicenseShortName", {}).get("value", "")
            license_url = extmeta.get("LicenseUrl", {}).get("value") or None
            attribution = (
                _strip_html(extmeta.get("Attribution", {}).get("value")) or None
            )

            results.append(
                StockImage(
                    id=str(page.get("pageid") or raw_title),
                    source="wikimedia",
                    url_page=info.get("descriptionurl")
                    or f"https://commons.wikimedia.org/wiki/{raw_title}",
                    url_original=info.get("url", ""),
                    url_thumb=info.get("thumburl") or info.get("url", ""),
                    title=clean_title,
                    author=author or None,
                    width=info.get("width"),
                    height=info.get("height"),
                    license=license_name or None,
                    license_url=license_url,
                    attribution=attribution,
                    extra={
                        "license": license_name,
                        "size_bytes": info.get("size"),
                        "mime": info.get("mime"),
                    },
                )
            )
        return results

    def build_request(self, query: SearchRequest) -> Tuple[str, Dict[str, Any]]:
        """Build the Wikimedia Commons search request."""
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": query.term,
            "gsrnamespace": "6",
            "gsrlimit": query.limit,
            "gsroffset": query.offset,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": "400",
            "format": "json",
            "formatversion": "2",
        }
        return self.base_url, {"params": params}

    def parse_response(
        self, response: httpx.Response, query: SearchRequest
    ) -> List[StockImage]:
        """Parse the Wikimedia Commons search results."""
        return self._parse_payload(response.json())

    def client_headers(self, query: SearchRequest) -> Dict[str, str]:
        """Return the default provider headers for the request."""
        return self.headers
