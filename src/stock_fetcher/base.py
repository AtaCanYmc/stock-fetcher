import hashlib
import json
import re
from abc import ABC, abstractmethod
from typing import Any, Callable, List, Optional, Tuple
from urllib.parse import quote, quote_plus

import httpx

from .cache import BaseCache, parse_cache_control_ttl
from .models import StockImage
from .pagination import (
    PaginatedResult,
    PaginationMetadata,
    _clamp_limit,
    build_next_cursor,
    build_prev_cursor,
    normalize_pagination,
)
from .rate_limit import (
    AdaptiveRateLimiter,
    RateLimitInfo,
    default_rate_limiter,
)


def mask_credentials(error: Any, api_key: str = "") -> str:
    """Mask credentials and common auth parameters from error messages."""
    err_msg = str(error)
    if api_key:
        err_msg = err_msg.replace(api_key, "***")
        try:
            q1 = quote(api_key)
            if q1 != api_key:
                err_msg = err_msg.replace(q1, "***")
            q2 = quote_plus(api_key)
            if q2 != api_key and q2 != q1:
                err_msg = err_msg.replace(q2, "***")
        except Exception:
            pass

    err_msg = re.sub(
        r"(key|client_id|access_key|token|api_key)=([a-zA-Z0-9_\-\.]+)",
        r"\1=***",
        err_msg,
        flags=re.IGNORECASE,
    )
    err_msg = re.sub(
        r"(Bearer\s+)([a-zA-Z0-9_\-\.]+)",
        r"\1***",
        err_msg,
        flags=re.IGNORECASE,
    )
    return err_msg


class BaseFetcher(ABC):
    """Abstract base class for all image fetcher clients."""

    _cache_uses_api_key = True
    _pagination_max_limit = 100
    _pagination_uses_offset = False

    def __init__(
        self,
        api_key: str = "",
        cache: Optional[BaseCache] = None,
        rate_limiter: Optional[AdaptiveRateLimiter] = None,
    ):
        self.api_key = api_key.strip() if api_key else ""
        self.cache = cache
        self.rate_limiter = rate_limiter or default_rate_limiter

    @property
    @abstractmethod
    def name(self) -> str:
        """Normalized lowercase provider name."""
        pass

    def _quota_credential(self, api_key: Optional[str] = None) -> str:
        if not self._cache_uses_api_key:
            return ""
        return self.api_key if api_key is None else api_key

    @property
    def rate_limit_info(self) -> Optional[RateLimitInfo]:
        """Return the most recently parsed rate limit information for this provider."""
        return self.rate_limiter.get_rate_limit(
            self.name, credential=self._quota_credential()
        )

    @staticmethod
    def sanitize_search_params(
        term: str, limit: int, max_limit: int = 100
    ) -> Tuple[str, int]:
        """Validate search query and enforce safe pagination bounds.

        Args:
            term: The search query string.
            limit: Requested number of items.
            max_limit: Upper bound ceiling to prevent rate limit abuse.

        Returns:
            Tuple[str, int]: Cleaned term and clamped limit.

        Raises:
            ValueError: If term is empty or invalid.
        """
        if not isinstance(term, str) or not term.strip():
            raise ValueError("Search term cannot be empty.")

        clean_term = term.replace("\0", "").strip()[:500]
        if not clean_term:
            raise ValueError("Search term cannot be empty.")

        return clean_term, _clamp_limit(limit, max_limit)

    def normalize_pagination(
        self,
        limit: int,
        page: Optional[int] = None,
        offset: Optional[int] = None,
        cursor: Optional[str] = None,
        max_limit: int = 100,
    ) -> Tuple[int, int, int]:
        """Reconcile and normalize pagination parameters across providers.

        Returns:
            Tuple[int, int, int]: (clamped_limit, normalized_page, normalized_offset)
        """
        return normalize_pagination(
            limit=limit,
            page=page,
            offset=offset,
            cursor=cursor,
            max_limit=max_limit,
        )

    def _normalize_search_pagination(
        self, limit: int, page: int, cursor: Optional[str]
    ) -> Tuple[int, int, int]:
        limit, page, offset = self.normalize_pagination(
            limit=limit, page=page, cursor=cursor, max_limit=self._pagination_max_limit
        )
        if self._pagination_uses_offset:
            page = offset // limit + 1
        else:
            offset = (page - 1) * limit
        return limit, page, offset

    def _mask_error(self, exc: Exception, *, api_key: Optional[str] = None) -> str:
        """Mask credentials from exception messages before surfacing to callers."""
        credential = self.api_key if api_key is None else api_key
        return mask_credentials(exc, api_key=credential)

    def _cache_key(
        self,
        term: str,
        limit: int,
        page: int,
        offset: Optional[int],
        api_key: Optional[str],
    ) -> str:
        position = ("page", page) if offset is None else ("offset", offset)
        credential = ""
        if self._cache_uses_api_key:
            credential = self.api_key if api_key is None else api_key
        identity = json.dumps([self.name, term, limit, position, credential])
        # Legacy entries lack the request identity and may have ignored freshness.
        return "search:v2:" + hashlib.sha256(identity.encode("utf-8")).hexdigest()

    def _get_cached_results(
        self,
        term: str,
        limit: int,
        page: int = 1,
        *,
        offset: Optional[int] = None,
        api_key: Optional[str] = None,
    ) -> Optional[List[StockImage]]:
        """Retrieve cached results if cache is configured and entry is unexpired."""
        if not self.cache:
            return None
        key = self._cache_key(term, limit, page, offset, api_key)
        cached_data = self.cache.get(key)
        if cached_data is not None:
            return [StockImage(**item) for item in cached_data]
        return None

    def _save_cached_results(
        self,
        term: str,
        limit: int,
        results: List[StockImage],
        headers: Any = None,
        page: int = 1,
        *,
        offset: Optional[int] = None,
        api_key: Optional[str] = None,
    ) -> None:
        """Store results into cache honoring upstream Cache-Control headers."""
        if not self.cache:
            return
        ttl = parse_cache_control_ttl(headers)
        if ttl == 0:
            return
        key = self._cache_key(term, limit, page, offset, api_key)
        data = [img.to_dict() for img in results]
        self.cache.set(key, data, ttl=ttl)

    def _request_with_retry(
        self,
        client: httpx.Client,
        method: str,
        url: str,
        *,
        api_key: Optional[str] = None,
        should_retry: Optional[Callable[[httpx.Response], bool]] = None,
        **kwargs: Any,
    ) -> httpx.Response:
        """Execute a synchronous HTTP request with adaptive pacing and exponential backoff on 429."""
        if method.upper() == "GET":
            fetcher = lambda: client.get(url, **kwargs)  # noqa: E731
        else:
            fetcher = lambda: client.request(method, url, **kwargs)  # noqa: E731

        credential = self._quota_credential(api_key)
        return self.rate_limiter.execute_sync(
            fetch_func=fetcher,
            provider=self.name,
            credential=credential,
            mask_error_func=lambda exc: self._mask_error(exc, api_key=credential),
            should_retry=should_retry,
        )

    async def _arequest_with_retry(
        self,
        client: httpx.AsyncClient,
        method: str,
        url: str,
        *,
        api_key: Optional[str] = None,
        should_retry: Optional[Callable[[httpx.Response], bool]] = None,
        **kwargs: Any,
    ) -> httpx.Response:
        """Execute an asynchronous HTTP request with adaptive pacing and exponential backoff on 429."""
        if method.upper() == "GET":
            afetcher = lambda: client.get(url, **kwargs)  # noqa: E731
        else:
            afetcher = lambda: client.request(method, url, **kwargs)  # noqa: E731

        credential = self._quota_credential(api_key)
        return await self.rate_limiter.execute_async(
            afetch_func=afetcher,
            provider=self.name,
            credential=credential,
            mask_error_func=lambda exc: self._mask_error(exc, api_key=credential),
            should_retry=should_retry,
        )

    @abstractmethod
    def search(
        self,
        term: str,
        limit: int = 15,
        page: int = 1,
        cursor: Optional[str] = None,
    ) -> List[StockImage]:
        """Synchronous search for images based on a search term and pagination cursor."""
        pass

    @abstractmethod
    async def asearch(
        self,
        term: str,
        limit: int = 15,
        page: int = 1,
        cursor: Optional[str] = None,
    ) -> List[StockImage]:
        """Asynchronous non-blocking search for images using httpx."""
        pass

    def search_paginated(
        self,
        term: str,
        limit: int = 15,
        page: int = 1,
        cursor: Optional[str] = None,
    ) -> PaginatedResult:
        """Synchronous search returning a container with deterministic pagination cursors."""
        safe_limit, norm_page, norm_offset = self._normalize_search_pagination(
            limit, page, cursor
        )
        items = self.search(term=term, limit=safe_limit, page=norm_page, cursor=cursor)
        return self._paginated_result(items, safe_limit, norm_page, norm_offset)

    async def asearch_paginated(
        self,
        term: str,
        limit: int = 15,
        page: int = 1,
        cursor: Optional[str] = None,
    ) -> PaginatedResult:
        """Asynchronous search returning a container with deterministic pagination cursors."""
        safe_limit, norm_page, norm_offset = self._normalize_search_pagination(
            limit, page, cursor
        )
        items = await self.asearch(
            term=term, limit=safe_limit, page=norm_page, cursor=cursor
        )
        return self._paginated_result(items, safe_limit, norm_page, norm_offset)

    @staticmethod
    def _paginated_result(
        items: List[StockImage], limit: int, page: int, offset: int
    ) -> PaginatedResult:
        next_cursor = build_next_cursor(page, limit, len(items), offset)
        metadata = PaginationMetadata(
            page=page,
            offset=offset,
            limit=limit,
            count=len(items),
            has_more=next_cursor is not None,
            next_cursor=next_cursor,
            prev_cursor=build_prev_cursor(page, limit, offset),
        )
        return PaginatedResult(items=items, pagination=metadata)
