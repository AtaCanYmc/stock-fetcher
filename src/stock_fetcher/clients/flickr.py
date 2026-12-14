import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from ..cache import BaseCache
from ..models import StockImage
from ..provider import HTTPProviderClient, SearchRequest


def _normalize_flickr_url(raw_url: str) -> str:
    """Ensure Flickr image URLs have a valid https scheme."""
    if not raw_url:
        return ""
    if raw_url.startswith("//"):
        return f"https:{raw_url}"
    if raw_url.startswith("http://") or raw_url.startswith("https://"):
        return raw_url
    return f"https://{raw_url.lstrip('/')}"


class FlickrClient(HTTPProviderClient):
    """Client for scraping Creative Commons licensed images from Flickr."""

    name = "flickr"
    display_name = "Flickr"
    access_mode = "HTML Scraper"

    _cache_uses_api_key = False
    _pagination_max_limit = 50

    def __init__(self, api_key: str = "", cache: Optional[BaseCache] = None):
        super().__init__(api_key=api_key, cache=cache)
        self.base_url = "https://www.flickr.com/search/"
        self.headers = {"User-Agent": "Mozilla/5.0 (compatible; StockFetcher/0.3.0)"}

    def _parse_html(self, html_text: str, limit: int) -> List[StockImage]:
        soup = BeautifulSoup(html_text, "html.parser")
        images: List[StockImage] = []

        for img in soup.find_all("img"):
            src = img.get("src")
            if not src:
                continue

            normalized_src = _normalize_flickr_url(src)
            parsed_src = urlparse(normalized_src)
            hostname = (parsed_src.hostname or "").lower()
            if hostname == "staticflickr.com" or hostname.endswith(".staticflickr.com"):
                hi_res = re.sub(r"_[a-z]\.jpg", "_b.jpg", normalized_src)
                img_id = hi_res.split("/")[-1].split("_")[0]

                if any(existing.id == img_id for existing in images):
                    continue

                images.append(
                    StockImage(
                        id=img_id,
                        source="flickr",
                        url_page=f"https://www.flickr.com/photo.gne?id={img_id}",
                        url_original=hi_res,
                        url_thumb=normalized_src,
                        title=img.get("alt") or "",
                    )
                )

                if len(images) >= limit:
                    break

        return images

    def build_request(self, query: SearchRequest) -> Tuple[str, Dict[str, Any]]:
        """Build the Flickr search request."""
        params = {
            "text": query.term,
            "license": "4,5,6,9,10",
            "page": query.page,
        }
        return self.base_url, {"params": params}

    def parse_response(
        self, response: httpx.Response, query: SearchRequest
    ) -> List[StockImage]:
        """Parse the Flickr search results."""
        return self._parse_html(response.text, query.limit)

    def client_headers(self, query: SearchRequest) -> Dict[str, str]:
        """Return the default provider headers for the request."""
        return self.headers
