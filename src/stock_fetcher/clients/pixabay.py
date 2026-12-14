import os
from typing import Any, Dict, List, Optional, Tuple

import httpx

from ..cache import BaseCache
from ..exceptions import APIConnectionError
from ..models import StockImage
from ..provider import HTTPProviderClient, ProviderAuth, SearchRequest
from .pixabay_web import PixabayWebClient


class PixabayClient(HTTPProviderClient):
    """Search Pixabay photos through the API or an accessible web listing."""

    name = "pixabay"
    display_name = "Pixabay"
    access_mode = "API / HTML"
    api_key_env = "PIXABAY_API_KEY"
    auth = ProviderAuth.API_ONLY

    def __init__(self, api_key: str = "", cache: Optional[BaseCache] = None):
        super().__init__(
            api_key=(api_key or "").strip() or os.getenv("PIXABAY_API_KEY", ""),
            cache=cache,
        )
        self.base_url = "https://pixabay.com/api/"

    def _parse_payload(self, data: Dict[str, Any]) -> List[StockImage]:
        if "error" in data:
            raise APIConnectionError(f"Pixabay API error: {data['error']}")

        results: List[StockImage] = []
        for item in data.get("hits", []):
            user = item.get("user", "")
            results.append(
                StockImage(
                    id=str(item.get("id", "")),
                    source="pixabay",
                    url_page=item.get("pageURL", ""),
                    url_original=item.get("largeImageURL", ""),
                    url_thumb=item.get("previewURL", ""),
                    title=item.get("tags", ""),
                    author=user,
                    width=item.get("imageWidth"),
                    height=item.get("imageHeight"),
                    license="Pixabay Content License",
                    license_url="https://pixabay.com/service/license-summary/",
                    attribution=f"Image by {user} on Pixabay" if user else None,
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

    def search(
        self, term: str, limit: int = 15, page: int = 1, cursor: Optional[str] = None
    ) -> List[StockImage]:
        """Use the web backend when no API credential is configured."""
        if not self.api_key:
            web = PixabayWebClient(cache=self.cache, rate_limiter=self.rate_limiter)
            return web.search(term, limit, page, cursor)
        return super().search(term, limit, page, cursor)

    async def asearch(
        self, term: str, limit: int = 15, page: int = 1, cursor: Optional[str] = None
    ) -> List[StockImage]:
        """Use the web backend when no API credential is configured."""
        if not self.api_key:
            web = PixabayWebClient(cache=self.cache, rate_limiter=self.rate_limiter)
            return await web.asearch(term, limit, page, cursor)
        return await super().asearch(term, limit, page, cursor)
