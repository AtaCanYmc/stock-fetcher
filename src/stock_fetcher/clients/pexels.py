import os
from typing import Any, Dict, List, Optional, Tuple

import httpx

from ..cache import BaseCache
from ..models import StockImage
from ..provider import HTTPProviderClient, ProviderAuth, SearchRequest
from .pexels_web import PexelsWebClient


class PexelsClient(HTTPProviderClient):
    """Search Pexels photos through the API or an accessible web listing."""

    name = "pexels"
    display_name = "Pexels"
    access_mode = "API / HTML"
    api_key_env = "PEXELS_API_KEY"
    auth = ProviderAuth.API_ONLY

    _pagination_max_limit = 80

    def __init__(self, api_key: str = "", cache: Optional[BaseCache] = None):
        super().__init__(
            api_key=(api_key or "").strip() or os.getenv("PEXELS_API_KEY", ""),
            cache=cache,
        )
        self.base_url = "https://api.pexels.com/v1"

    def _parse_payload(self, data: Dict[str, Any]) -> List[StockImage]:
        results: List[StockImage] = []
        for item in data.get("photos", []):
            src_dict = item.get("src", {})
            photographer = item.get("photographer", "")
            results.append(
                StockImage(
                    id=str(item.get("id", "")),
                    source="pexels",
                    url_page=item.get("url", ""),
                    url_original=src_dict.get("original", ""),
                    url_thumb=src_dict.get("tiny") or src_dict.get("small"),
                    title=item.get("alt") or "",
                    author=photographer,
                    width=item.get("width"),
                    height=item.get("height"),
                    license="Pexels License",
                    license_url="https://www.pexels.com/license/",
                    attribution=(
                        f"Photo by {photographer} on Pexels" if photographer else None
                    ),
                    extra={
                        "photographer_url": item.get("photographer_url"),
                        "avg_color": item.get("avg_color"),
                    },
                )
            )
        return results

    def build_request(self, query: SearchRequest) -> Tuple[str, Dict[str, Any]]:
        """Build the Pexels search request."""
        params = {"query": query.term, "per_page": query.limit, "page": query.page}
        return f"{self.base_url}/search", {
            "params": params,
            "headers": {"Authorization": query.api_key},
        }

    def parse_response(
        self, response: httpx.Response, query: SearchRequest
    ) -> List[StockImage]:
        """Parse the Pexels search results."""
        return self._parse_payload(response.json())

    def search(
        self, term: str, limit: int = 15, page: int = 1, cursor: Optional[str] = None
    ) -> List[StockImage]:
        """Use the web backend when no API credential is configured."""
        if not self.api_key:
            web = PexelsWebClient(cache=self.cache, rate_limiter=self.rate_limiter)
            return web.search(term, limit, page, cursor)
        return super().search(term, limit, page, cursor)

    async def asearch(
        self, term: str, limit: int = 15, page: int = 1, cursor: Optional[str] = None
    ) -> List[StockImage]:
        """Use the web backend when no API credential is configured."""
        if not self.api_key:
            web = PexelsWebClient(cache=self.cache, rate_limiter=self.rate_limiter)
            return await web.asearch(term, limit, page, cursor)
        return await super().asearch(term, limit, page, cursor)
