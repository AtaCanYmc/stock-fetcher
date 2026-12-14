from typing import Any, Dict, List, Optional, Tuple

import httpx

from ..cache import BaseCache
from ..exceptions import APIConnectionError
from ..models import StockImage
from ..provider import HTTPProviderClient, ProviderAuth, SearchRequest


class PixabayClient(HTTPProviderClient):
    """Client for fetching copyright-free images from Pixabay."""

    name = "pixabay"
    display_name = "Pixabay"
    access_mode = "REST API"
    api_key_env = "PIXABAY_API_KEY"
    auth = ProviderAuth.REQUIRED

    def __init__(self, api_key: str = "", cache: Optional[BaseCache] = None):
        super().__init__(api_key=api_key, cache=cache)
        self.base_url = "https://pixabay.com/api/"

    def _parse_payload(self, data: Dict[str, Any]) -> List[StockImage]:
        if "error" in data:
            raise APIConnectionError(f"Pixabay API error: {data['error']}")

        results: List[StockImage] = []
        for item in data.get("hits", []):
            results.append(
                StockImage(
                    id=str(item.get("id", "")),
                    source="pixabay",
                    url_page=item.get("pageURL", ""),
                    url_original=item.get("largeImageURL", ""),
                    url_thumb=item.get("previewURL", ""),
                    title=item.get("tags", ""),
                    author=item.get("user", ""),
                    width=item.get("imageWidth"),
                    height=item.get("imageHeight"),
                    extra={
                        "views": item.get("views"),
                        "downloads": item.get("downloads"),
                        "likes": item.get("likes"),
                    },
                )
            )
        return results

    def build_request(self, query: SearchRequest) -> Tuple[str, Dict[str, Any]]:
        """Build the Pixabay search request."""
        params = {
            "key": query.api_key,
            "q": query.term,
            "per_page": query.limit,
            "page": query.page,
            "image_type": "photo",
        }
        return self.base_url, {"params": params}

    def parse_response(
        self, response: httpx.Response, query: SearchRequest
    ) -> List[StockImage]:
        """Parse the Pixabay search results."""
        return self._parse_payload(response.json())
