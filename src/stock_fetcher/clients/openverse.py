from typing import Any, Dict, List, Optional, Tuple

import httpx

from ..cache import BaseCache
from ..exceptions import APIConnectionError
from ..models import StockImage
from ..provider import HTTPProviderClient, ProviderAuth, SearchRequest


class OpenverseClient(HTTPProviderClient):
    """Client for fetching openly licensed media from Openverse."""

    name = "openverse"
    display_name = "Openverse"
    access_mode = "REST API"
    api_key_env = "OPENVERSE_API_KEY"
    auth = ProviderAuth.OPTIONAL
    _authentication_label = "Openverse authentication"

    def __init__(self, api_key: str = "", cache: Optional[BaseCache] = None):
        super().__init__(api_key=api_key, cache=cache)
        self.base_url = "https://api.openverse.org/v1/images/"

    def _get_headers(self, api_key: Optional[str] = None) -> Dict[str, str]:
        from .. import __version__

        headers = {
            "User-Agent": f"stock-fetcher/{__version__} (https://github.com/AtaCanYmc/stock-fetcher)"
        }
        credential = self.api_key if api_key is None else api_key
        if credential:
            headers["Authorization"] = f"Bearer {credential}"
        return headers

    def _parse_payload(self, data: Dict[str, Any]) -> List[StockImage]:
        if "detail" in data:
            raise APIConnectionError(f"Openverse API error: {data['detail']}")

        results: List[StockImage] = []
        for item in data.get("results", []):
            raw_license = item.get("license")
            license_version = item.get("license_version")
            normalized_license = (
                f"{raw_license} {license_version}".strip() if raw_license else None
            )
            license_url = item.get("license_url") or None
            attribution = item.get("attribution") or None
            results.append(
                StockImage(
                    id=str(item.get("id", "")),
                    source="openverse",
                    url_page=item.get("foreign_landing_url")
                    or item.get("detail_url", ""),
                    url_original=item.get("url", ""),
                    url_thumb=item.get("thumbnail") or item.get("url", ""),
                    title=item.get("title", "") or "",
                    author=item.get("creator") or None,
                    width=item.get("width"),
                    height=item.get("height"),
                    license=normalized_license,
                    license_url=license_url,
                    attribution=attribution,
                    extra={
                        "license": raw_license,
                        "license_version": license_version,
                        "license_url": license_url,
                        "provider": item.get("provider"),
                        "attribution": attribution,
                    },
                )
            )
        return results

    def build_request(self, query: SearchRequest) -> Tuple[str, Dict[str, Any]]:
        """Build the Openverse search request."""
        params = {
            "q": query.term,
            "page_size": query.limit,
            "page": query.page,
        }
        return self.base_url, {"params": params}

    def parse_response(
        self, response: httpx.Response, query: SearchRequest
    ) -> List[StockImage]:
        """Parse the Openverse search results."""
        return self._parse_payload(response.json())

    def client_headers(self, query: SearchRequest) -> Dict[str, str]:
        """Return the default provider headers for the request."""
        return self._get_headers(query.api_key)
