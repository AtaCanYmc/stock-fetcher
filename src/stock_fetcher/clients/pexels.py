import os
from typing import Any, Dict, List, Optional

import httpx

from ..base import BaseFetcher
from ..cache import BaseCache
from ..exceptions import APIConnectionError, AuthenticationError
from ..models import StockImage
from .pexels_web import PexelsWebClient


class PexelsClient(BaseFetcher):
    """Search Pexels photos through the API or an accessible web listing."""

    _pagination_max_limit = 80

    def __init__(self, api_key: str = "", cache: Optional[BaseCache] = None):
        super().__init__(
            api_key=(api_key or "").strip() or os.getenv("PEXELS_API_KEY", ""),
            cache=cache,
        )
        self.base_url = "https://api.pexels.com/v1"

    @property
    def name(self) -> str:
        return "pexels"

    def _parse_payload(self, data: Dict[str, Any]) -> List[StockImage]:
        results: List[StockImage] = []
        for item in data.get("photos", []):
            src_dict = item.get("src", {})
            results.append(
                StockImage(
                    id=str(item.get("id", "")),
                    source="pexels",
                    url_page=item.get("url", ""),
                    url_original=src_dict.get("original", ""),
                    url_thumb=src_dict.get("tiny") or src_dict.get("small"),
                    title=item.get("alt") or "",
                    author=item.get("photographer", ""),
                    width=item.get("width"),
                    height=item.get("height"),
                    extra={
                        "photographer_url": item.get("photographer_url"),
                        "avg_color": item.get("avg_color"),
                    },
                )
            )
        return results

    def _mask_error(self, exc: Exception) -> str:
        err_msg = str(exc)
        if self.api_key and self.api_key in err_msg:
            err_msg = err_msg.replace(self.api_key, "***")
        return err_msg

    def search(
        self,
        term: str,
        limit: int = 15,
        page: int = 1,
        cursor: Optional[str] = None,
    ) -> List[StockImage]:
        api_key = self.api_key
        if not api_key:
            web = PexelsWebClient(cache=self.cache, rate_limiter=self.rate_limiter)
            return web.search(term, limit=limit, page=page, cursor=cursor)

        clean_term, _ = self.sanitize_search_params(
            term, limit, max_limit=self._pagination_max_limit
        )
        safe_limit, norm_page, _ = self._normalize_search_pagination(
            limit, page, cursor
        )

        cached = self._get_cached_results(
            clean_term, safe_limit, page=norm_page, api_key=api_key
        )
        if cached is not None:
            return cached

        url = f"{self.base_url}/search"
        headers = {"Authorization": api_key}
        params = {"query": clean_term, "per_page": safe_limit, "page": norm_page}

        try:
            with httpx.Client(timeout=30.0) as client:
                response = self._request_with_retry(
                    client, "GET", url, headers=headers, params=params
                )
                if response.status_code in (401, 403):
                    raise AuthenticationError(
                        f"Authentication failed with status code {response.status_code}."
                    )
                response.raise_for_status()
                images = self._parse_payload(response.json())
                self._save_cached_results(
                    clean_term,
                    safe_limit,
                    images,
                    response.headers,
                    page=norm_page,
                    api_key=api_key,
                )
                return images
        except httpx.HTTPError as e:
            raise APIConnectionError(
                f"Failed to fetch from Pexels: {self._mask_error(e)}"
            )

    async def asearch(
        self,
        term: str,
        limit: int = 15,
        page: int = 1,
        cursor: Optional[str] = None,
    ) -> List[StockImage]:
        api_key = self.api_key
        if not api_key:
            web = PexelsWebClient(cache=self.cache, rate_limiter=self.rate_limiter)
            return await web.asearch(term, limit=limit, page=page, cursor=cursor)

        clean_term, _ = self.sanitize_search_params(
            term, limit, max_limit=self._pagination_max_limit
        )
        safe_limit, norm_page, _ = self._normalize_search_pagination(
            limit, page, cursor
        )

        cached = self._get_cached_results(
            clean_term, safe_limit, page=norm_page, api_key=api_key
        )
        if cached is not None:
            return cached

        url = f"{self.base_url}/search"
        headers = {"Authorization": api_key}
        params = {"query": clean_term, "per_page": safe_limit, "page": norm_page}

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await self._arequest_with_retry(
                    client, "GET", url, headers=headers, params=params
                )
                if response.status_code in (401, 403):
                    raise AuthenticationError(
                        f"Authentication failed with status code {response.status_code}."
                    )
                response.raise_for_status()
                images = self._parse_payload(response.json())
                self._save_cached_results(
                    clean_term,
                    safe_limit,
                    images,
                    response.headers,
                    page=norm_page,
                    api_key=api_key,
                )
                return images
        except httpx.HTTPError as e:
            raise APIConnectionError(
                f"Failed to fetch from Pexels: {self._mask_error(e)}"
            )
