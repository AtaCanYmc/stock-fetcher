import asyncio
import inspect
import os
import re
from dataclasses import dataclass, field
from enum import Enum
from importlib import metadata
from threading import Lock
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
    ProviderPluginError,
    RateLimitExceededError,
    StockFetcherError,
    WebSearchBlockedError,
)
from .models import StockImage
from .provider import ProviderAuth, ProviderClient

PROVIDER_ENTRY_POINT_GROUP = "stock_fetcher.providers"
_PROVIDER_NAME = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")
_ENV_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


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

    _registration_lock = Lock()
    _clients: Dict[str, Type[ProviderClient]] = {
        client.name: client
        for client in (
            PexelsClient,
            PixabayClient,
            UnsplashClient,
            FlickrClient,
            WikimediaClient,
            OpenverseClient,
        )
    }

    @staticmethod
    def _installed_plugins() -> Dict[str, List[metadata.EntryPoint]]:
        entries = metadata.entry_points()
        group = (
            entries.select(group=PROVIDER_ENTRY_POINT_GROUP)
            if hasattr(entries, "select")
            else entries.get(PROVIDER_ENTRY_POINT_GROUP, ())
        )
        plugins: Dict[str, List[metadata.EntryPoint]] = {}
        for entry in group:
            name = entry.name.lower().strip()
            if name != "all" and _PROVIDER_NAME.fullmatch(name):
                plugins.setdefault(name, []).append(entry)
        return plugins

    @staticmethod
    def _validate_plugin(client: object, name: str) -> Type[ProviderClient]:
        if (
            not isinstance(client, type)
            or not issubclass(client, ProviderClient)
            or inspect.isabstract(client)
        ):
            raise ProviderPluginError(
                f"Provider '{name}' must expose a concrete ProviderClient class."
            )
        if client.name != name or name == "all" or not _PROVIDER_NAME.fullmatch(name):
            raise ProviderPluginError(
                f"Provider '{name}' must declare a matching lowercase name other than 'all'."
            )
        if not isinstance(client.auth, ProviderAuth) or (
            client.api_key_env is not None
            and (
                not isinstance(client.api_key_env, str)
                or not _ENV_NAME.fullmatch(client.api_key_env)
            )
        ):
            raise ProviderPluginError(
                f"Provider '{name}' has invalid authentication metadata."
            )
        if not isinstance(client.access_mode, str) or not client.access_mode.strip():
            raise ProviderPluginError(
                f"Provider '{name}' must declare a text access mode."
            )
        try:
            inspect.signature(client).bind(api_key="", cache=None)
        except (TypeError, ValueError):
            raise ProviderPluginError(
                f"Provider '{name}' must accept api_key and cache keyword arguments."
            ) from None
        return client

    @classmethod
    def register(cls, client: Type[ProviderClient]) -> None:
        """Register a provider class for the current process without replacing a provider."""
        name = getattr(client, "name", None)
        if not isinstance(name, str):
            raise ProviderPluginError("A provider plugin must declare its name.")
        cls._validate_plugin(client, name)
        if cls._clients.get(name) is client:
            return
        installed = name in cls._installed_plugins()
        with cls._registration_lock:
            if cls._clients.get(name) is client:
                return
            if name in cls._clients or installed:
                raise ProviderPluginError(f"Provider '{name}' is already registered.")
            cls._clients[name] = client

    @classmethod
    def provider_names(cls) -> List[str]:
        """List core, registered, and installed provider names without importing plugins."""
        registered = list(cls._clients)
        return registered + sorted(cls._installed_plugins().keys() - set(registered))

    @classmethod
    def provider_type(cls, provider: str) -> Type[ProviderClient]:
        """Resolve a provider class, loading its installed plugin only when needed."""
        name = provider.lower().strip()
        if name in cls._clients:
            return cls._clients[name]
        plugins = cls._installed_plugins()
        entries = plugins.get(name, [])
        if not entries:
            available = list(dict.fromkeys((*cls._clients, *sorted(plugins))))
            raise ProviderNotFoundError(
                f"Provider '{provider}' is not supported. Available providers: {available}"
            )
        if len(entries) != 1:
            raise ProviderPluginError(
                f"Multiple installed plugins declare provider '{name}'."
            )
        try:
            client = entries[0].load()
        except (Exception, SystemExit):
            raise ProviderPluginError(
                f"Could not load provider plugin '{name}'."
            ) from None
        return cls._validate_plugin(client, name)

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
        client = cls.provider_type(provider)
        try:
            return client(api_key=api_key, cache=cache)
        except StockFetcherError:
            raise
        except (Exception, SystemExit):
            raise ProviderPluginError(
                f"Could not initialize provider '{client.name}'."
            ) from None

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
        requested = cls.provider_names() if providers is None else providers
        targets = list(
            dict.fromkeys(provider.lower().strip() for provider in requested)
        )

        async def _query_single(provider: str) -> ProviderSearchOutcome:
            try:
                env_key = cls.provider_type(provider).api_key_env
                api_key = keys_map.get(provider, "") or (
                    os.getenv(env_key, "") if env_key else ""
                )
                client = cls.get(provider, api_key=api_key, cache=cache)
                images = await client.asearch(
                    clean_term, limit=limit, page=page, cursor=cursor
                )
            except ProviderNotFoundError:
                return ProviderSearchOutcome(ProviderSearchStatus.UNKNOWN_PROVIDER)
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
