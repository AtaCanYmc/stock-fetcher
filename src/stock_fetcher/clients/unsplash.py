import os
from typing import Any, Dict, List, Optional, Tuple

import httpx

from ..cache import BaseCache
from ..models import StockImage
from ..provider import HTTPProviderClient, ProviderAuth, SearchRequest
from .unsplash_web import UnsplashWebClient


class UnsplashClient(HTTPProviderClient):
    """Search Unsplash photos through the API or an accessible web listing."""

    name = "unsplash"
    display_name = "Unsplash"
    access_mode = "API / HTML"
    api_key_env = "UNSPLASH_API_KEY"
    auth = ProviderAuth.API_ONLY
    _missing_credentials_message = "Unsplash requires an API key (client_id)."

    _pagination_max_limit = 30

    def __init__(self, api_key: str = "", cache: Optional[BaseCache] = None):
        super().__init__(
            api_key=(api_key or "").strip() or os.getenv("UNSPLASH_API_KEY", ""),
            cache=cache,
        )
        self.base_url = "https://api.unsplash.com"

    def _parse_payload(self, data: Dict[str, Any]) -> List[StockImage]:
        results: List[StockImage] = []
        for item in data.get("results", []):
            links_dict = item.get("links", {})
            urls_dict = item.get("urls", {})
            user_dict = item.get("user", {})
            author = user_dict.get("username") or user_dict.get("name", "")
            results.append(
                StockImage(
                    id=str(item.get("id", "")),
                    source="unsplash",
                    url_page=links_dict.get("html", ""),
                    url_original=urls_dict.get("raw") or urls_dict.get("full", ""),
                    url_thumb=urls_dict.get("thumb") or urls_dict.get("small"),
                    title=item.get("description") or item.get("alt_description") or "",
                    author=author,
                    width=item.get("width"),
                    height=item.get("height"),
                    license="Unsplash License",
                    license_url="https://unsplash.com/license",
                    attribution=f"Photo by {author} on Unsplash" if author else None,
                    extra={
                        "likes": item.get("likes"),
                        "created_at": item.get("created_at"),
                    },
                )
            )
        return results

    def build_request(self, query: SearchRequest) -> Tuple[str, Dict[str, Any]]:
        """Build the Unsplash search request."""
        params = {
            "query": query.term,
            "per_page": query.limit,
            "page": query.page,
            "client_id": query.api_key,
            "order_by": "relevant",
        }
        return f"{self.base_url}/search/photos", {"params": params}

    def parse_response(
        self, response: httpx.Response, query: SearchRequest
    ) -> List[StockImage]:
        """Parse the Unsplash search results."""
        return self._parse_payload(response.json())

    def search(
        self, term: str, limit: int = 15, page: int = 1, cursor: Optional[str] = None
    ) -> List[StockImage]:
        """Use the web backend when no API credential is configured."""
        if not self.api_key:
            web = UnsplashWebClient(cache=self.cache, rate_limiter=self.rate_limiter)
            return web.search(term, limit, page, cursor)
        return super().search(term, limit, page, cursor)

    async def asearch(
        self, term: str, limit: int = 15, page: int = 1, cursor: Optional[str] = None
    ) -> List[StockImage]:
        """Use the web backend when no API credential is configured."""
        if not self.api_key:
            web = UnsplashWebClient(cache=self.cache, rate_limiter=self.rate_limiter)
            return await web.asearch(term, limit, page, cursor)
        return await super().asearch(term, limit, page, cursor)
