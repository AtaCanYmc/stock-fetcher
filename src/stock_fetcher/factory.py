import asyncio
import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Type

import httpx

from .base import BaseFetcher
from .cache import BaseCache
from .clients.flickr import FlickrClient
from .clients.openverse import OpenverseClient
from .clients.pexels import PexelsClient
from .clients.pixabay import PixabayClient
from .clients.unsplash import UnsplashClient
from .clients.wikimedia import WikimediaClient
from .exceptions import (
    APIConnectionError,
    AuthenticationError,
    MissingCredentialsError,
    ProviderNotFoundError,
    RateLimitExceededError,
    WebSearchBlockedError,
)
from .models import StockImage


class ProviderSearchStatus(str, Enum):
    """Outcome of a single provider in a multi-provider search."""

    SUCCESS = "success"
    EMPTY = "empty"
    MISSING_CREDENTIALS = "missing_credentials"
    AUTHENTICATION_FAILED = "authentication_failed"
    RATE_LIMITED = "rate_limited"
    WEB_SEARCH_BLOCKED = "web_search_blocked"
    UPSTREAM_ERROR = "upstream_error"
    UNKNOWN_PROVIDER = "unknown_provider"
    ERROR = "error"


@dataclass
class ProviderSearchOutcome:
    """Status and images for one provider, without raw exception messages."""

    status: ProviderSearchStatus
    images: List[StockImage] = field(default_factory=list)


class ClientFactory:
    """Factory for creating and managing fetcher clients with sync and async support."""

    _clients: Dict[str, Type[BaseFetcher]] = {
        "pexels": PexelsClient,
        "pixabay": PixabayClient,
        "unsplash": UnsplashClient,
        "flickr": FlickrClient,
        "wikimedia": WikimediaClient,
        "openverse": OpenverseClient,
    }

    _env_keys: Dict[str, str] = {
        "pexels": "PEXELS_API_KEY",
        "pixabay": "PIXABAY_API_KEY",
        "unsplash": "UNSPLASH_API_KEY",
        "flickr": "",
        "wikimedia": "",
        "openverse": "OPENVERSE_API_KEY",
    }

    @classmethod
    def get(
        cls,
        provider: str,
        api_key: str = "",
        cache: Optional[BaseCache] = None,
    ) -> BaseFetcher:
        """Get an instance of a provider client.

        Args:
            provider: The name of the provider (e.g. 'pixabay', 'pexels').
            api_key: The API key for the provider.
            cache: Optional response cache backend (MemoryCache or DiskCache).

        Returns:
            BaseFetcher: Client instance implementing both search() and asearch().

        Raises:
            ProviderNotFoundError: If the provider is unsupported.
        """
        provider_lower = provider.lower().strip()
        if provider_lower not in cls._clients:
            raise ProviderNotFoundError(
                f"Provider '{provider}' is not supported. "
                f"Available providers: {list(cls._clients.keys())}"
            )

        return cls._clients[provider_lower](api_key=api_key, cache=cache)

    @classmethod
    async def asearch_all(
        cls,
        term: str,
        limit: int = 5,
        page: int = 1,
        cursor: Optional[str] = None,
        api_keys: Optional[Dict[str, str]] = None,
        cache: Optional[BaseCache] = None,
        providers: Optional[List[str]] = None,
    ) -> Dict[str, List[StockImage]]:
        """Concurrently return only providers with images, preserving the legacy API."""
        try:
            outcomes = await cls.asearch_all_detailed(
                term,
                limit=limit,
                page=page,
                cursor=cursor,
                api_keys=api_keys,
                cache=cache,
                providers=providers or None,
            )
        except ValueError:
            return {}
        return {
            provider: outcome.images
            for provider, outcome in outcomes.items()
            if outcome.images
        }

    @classmethod
    async def asearch_all_detailed(
        cls,
        term: str,
        limit: int = 5,
        page: int = 1,
        cursor: Optional[str] = None,
        api_keys: Optional[Dict[str, str]] = None,
        cache: Optional[BaseCache] = None,
        providers: Optional[List[str]] = None,
    ) -> Dict[str, ProviderSearchOutcome]:
        """Concurrently return an outcome for each requested provider in input order.

        Args:
            term: Search query term.
            limit: Maximum photos to return per provider.
            page: 1-indexed page number for deterministic pagination.
            cursor: Opaque cursor string for deterministic pagination.
            api_keys: Optional mapping of provider names to API keys.
            cache: Optional shared cache backend.
            providers: Provider names, case-insensitive. None uses all registered
                providers. An empty list performs no searches.

        Returns:
            Mapping of normalized provider names to statuses and image lists. Duplicate
            provider names share a single request. Provider errors contain no raw messages.

        Raises:
            ValueError: If the search term is empty.
        """
        clean_term, _ = BaseFetcher.sanitize_search_params(term, limit)
        keys_map = {
            provider.lower().strip(): key.strip()
            for provider, key in (api_keys or {}).items()
            if key
        }
        requested = cls._clients if providers is None else providers
        targets = list(
            dict.fromkeys(provider.lower().strip() for provider in requested)
        )

        async def _query_single(provider: str) -> ProviderSearchOutcome:
            if provider not in cls._clients:
                return ProviderSearchOutcome(ProviderSearchStatus.UNKNOWN_PROVIDER)

            env_key = cls._env_keys.get(provider)
            api_key = keys_map.get(provider) or (
                os.getenv(env_key, "") if env_key else ""
            )
            try:
                client = cls.get(provider, api_key=api_key, cache=cache)
                images = await client.asearch(
                    clean_term, limit=limit, page=page, cursor=cursor
                )
            except MissingCredentialsError:
                return ProviderSearchOutcome(ProviderSearchStatus.MISSING_CREDENTIALS)
            except AuthenticationError:
                return ProviderSearchOutcome(ProviderSearchStatus.AUTHENTICATION_FAILED)
            except RateLimitExceededError:
                return ProviderSearchOutcome(ProviderSearchStatus.RATE_LIMITED)
            except WebSearchBlockedError:
                return ProviderSearchOutcome(ProviderSearchStatus.WEB_SEARCH_BLOCKED)
            except (
                APIConnectionError,
                httpx.HTTPError,
                TimeoutError,
                asyncio.TimeoutError,
            ):
                return ProviderSearchOutcome(ProviderSearchStatus.UPSTREAM_ERROR)
            except Exception:
                # A broken provider should not discard peers' results or expose secrets.
                return ProviderSearchOutcome(ProviderSearchStatus.ERROR)

            status = (
                ProviderSearchStatus.SUCCESS if images else ProviderSearchStatus.EMPTY
            )
            return ProviderSearchOutcome(status, images)

        outcomes = await asyncio.gather(
            *(_query_single(provider) for provider in targets)
        )
        return dict(zip(targets, outcomes))
