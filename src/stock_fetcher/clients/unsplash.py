from typing import Any, Dict, List, Optional, Tuple

import httpx

from ..cache import BaseCache
from ..models import StockImage
from ..provider import HTTPProviderClient, ProviderAuth, SearchRequest


class UnsplashClient(HTTPProviderClient):
    """Client for fetching copyright-free images from Unsplash."""

    name = "unsplash"
    display_name = "Unsplash"
    access_mode = "REST API"
    api_key_env = "UNSPLASH_API_KEY"
    auth = ProviderAuth.REQUIRED
    _missing_credentials_message = "Unsplash requires an API key (client_id)."

    _pagination_max_limit = 30

    def __init__(self, api_key: str = "", cache: Optional[BaseCache] = None):
        super().__init__(api_key=api_key, cache=cache)
        self.base_url = "https://api.unsplash.com"

    def _parse_payload(self, data: Dict[str, Any]) -> List[StockImage]:
        results: List[StockImage] = []
        for item in data.get("results", []):
            links_dict = item.get("links", {})
            urls_dict = item.get("urls", {})
            user_dict = item.get("user", {})
            results.append(
                StockImage(
                    id=str(item.get("id", "")),
                    source="unsplash",
                    url_page=links_dict.get("html", ""),
                    url_original=urls_dict.get("raw") or urls_dict.get("full", ""),
                    url_thumb=urls_dict.get("thumb") or urls_dict.get("small"),
                    title=item.get("description") or item.get("alt_description") or "",
                    author=user_dict.get("username") or user_dict.get("name", ""),
                    width=item.get("width"),
                    height=item.get("height"),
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
