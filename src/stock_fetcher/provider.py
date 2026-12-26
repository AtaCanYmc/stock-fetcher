"""Shared search lifecycle and HTTP template for image provider plugins."""

from abc import abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Mapping, Optional, Tuple

import httpx

from .base import BaseFetcher
from .exceptions import (
    APIConnectionError,
    AuthenticationError,
    MissingCredentialsError,
    ProviderPluginError,
)
from .models import StockImage


class ProviderAuth(str, Enum):
    """Credential requirements exposed by provider metadata."""

    NONE = "No"
    REQUIRED = "Yes"
    OPTIONAL = "Optional"
    API_ONLY = "API only"


@dataclass(frozen=True)
class SearchRequest:
    """Validated query, effective pagination, and request-scoped credential."""

    term: str
    limit: int
    page: int
    offset: int
    api_key: str = field(repr=False)


@dataclass
class SearchPage:
    """Provider results and optional headers for the shared cache policy."""

    images: List[StockImage]
    headers: Optional[Mapping[str, str]] = None


class ProviderClient(BaseFetcher):
    """Implement only page acquisition to reuse search, pagination, and caching."""

    name: str = ""
    api_key_env: Optional[str] = None
    auth = ProviderAuth.NONE
    access_mode = "Plugin"
    _missing_credentials_message: Optional[str] = None

    def _prepare_search(
        self, term: str, limit: int, page: int, cursor: Optional[str]
    ) -> SearchRequest:
        api_key = self.api_key
        if self.auth is ProviderAuth.REQUIRED and not api_key:
            raise MissingCredentialsError(
                self._missing_credentials_message or f"{self.name} requires an API key."
            )
        term, _ = self.sanitize_search_params(term, limit)
        limit, page, offset = self._normalize_search_pagination(limit, page, cursor)
        return SearchRequest(term, limit, page, offset, api_key)

    def _cached_page(self, query: SearchRequest) -> Optional[List[StockImage]]:
        return self._get_cached_results(
            query.term,
            query.limit,
            page=query.page,
            offset=query.offset if self._pagination_uses_offset else None,
            api_key=query.api_key,
        )

    def _store_page(self, query: SearchRequest, result: SearchPage) -> List[StockImage]:
        if (
            not isinstance(result, SearchPage)
            or not isinstance(result.images, list)
            or any(not isinstance(image, StockImage) for image in result.images)
        ):
            raise ProviderPluginError(
                f"Provider '{self.name}' must return a SearchPage containing StockImage results."
            )
        self._save_cached_results(
            query.term,
            query.limit,
            result.images,
            result.headers,
            page=query.page,
            offset=query.offset if self._pagination_uses_offset else None,
            api_key=query.api_key,
        )
        return result.images

    def search(
        self, term: str, limit: int = 15, page: int = 1, cursor: Optional[str] = None
    ) -> List[StockImage]:
        """Return cached or freshly fetched images for a synchronous query."""
        query = self._prepare_search(term, limit, page, cursor)
        cached = self._cached_page(query)
        if cached is not None:
            return cached
        return self._store_page(query, self.fetch_page(query))

    async def asearch(
        self, term: str, limit: int = 15, page: int = 1, cursor: Optional[str] = None
    ) -> List[StockImage]:
        """Return cached or freshly fetched images for an asynchronous query."""
        query = self._prepare_search(term, limit, page, cursor)
        cached = self._cached_page(query)
        if cached is not None:
            return cached
        return self._store_page(query, await self.afetch_page(query))

    @abstractmethod
    def fetch_page(self, query: SearchRequest) -> SearchPage:
        """Fetch and parse a page synchronously."""

    @abstractmethod
    async def afetch_page(self, query: SearchRequest) -> SearchPage:
        """Fetch and parse a page without blocking the event loop."""


class HTTPProviderClient(ProviderClient):
    """Template for providers that fetch one HTTP response per search page."""

    access_mode = "HTTP"
    display_name: Optional[str] = None
    _authentication_label: Optional[str] = None

    @abstractmethod
    def build_request(self, query: SearchRequest) -> Tuple[str, Dict[str, Any]]:
        """Build a search URL and the keyword arguments passed to httpx's GET."""

    @abstractmethod
    def parse_response(
        self, response: httpx.Response, query: SearchRequest
    ) -> List[StockImage]:
        """Parse a successful HTTP response into normalized images."""

    def client_headers(self, query: SearchRequest) -> Optional[Mapping[str, str]]:
        """Return default HTTP client headers for this request, if needed."""
        return None

    def should_retry_response(self, response: httpx.Response) -> bool:
        """Return True when an HTTP response should be retried by the rate limiter."""
        return False

    def _response_page(
        self, response: httpx.Response, query: SearchRequest
    ) -> SearchPage:
        if self.auth is not ProviderAuth.NONE and response.status_code in (401, 403):
            label = self._authentication_label or "Authentication"
            raise AuthenticationError(
                f"{label} failed with status code {response.status_code}."
            )
        response.raise_for_status()
        return SearchPage(self.parse_response(response, query), response.headers)

    def fetch_page(self, query: SearchRequest) -> SearchPage:
        """Make a synchronous GET using the shared retry policy."""
        url, kwargs = self.build_request(query)
        try:
            with httpx.Client(
                timeout=30.0, headers=self.client_headers(query)
            ) as client:
                response = self._request_with_retry(
                    client,
                    "GET",
                    url,
                    api_key=query.api_key,
                    should_retry=self.should_retry_response,
                    **kwargs,
                )
                return self._response_page(response, query)
        except httpx.HTTPError as exc:
            message = self._mask_error(exc, api_key=query.api_key)
            raise APIConnectionError(
                f"Failed to fetch from {self.display_name or self.name}: {message}"
            ) from None

    async def afetch_page(self, query: SearchRequest) -> SearchPage:
        """Make an asynchronous GET using the shared retry policy."""
        url, kwargs = self.build_request(query)
        try:
            async with httpx.AsyncClient(
                timeout=30.0, headers=self.client_headers(query)
            ) as client:
                response = await self._arequest_with_retry(
                    client,
                    "GET",
                    url,
                    api_key=query.api_key,
                    should_retry=self.should_retry_response,
                    **kwargs,
                )
                return self._response_page(response, query)
        except httpx.HTTPError as exc:
            message = self._mask_error(exc, api_key=query.api_key)
            raise APIConnectionError(
                f"Failed to fetch from {self.display_name or self.name}: {message}"
            ) from None
