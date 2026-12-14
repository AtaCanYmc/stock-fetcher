from .base import BaseFetcher
from .cache import BaseCache, CacheConfig, DiskCache, MemoryCache
from .clients.flickr import FlickrClient
from .clients.openverse import OpenverseClient
from .clients.pexels import PexelsClient
from .clients.pexels_web import PexelsVideo, PexelsWebClient
from .clients.pixabay import PixabayClient
from .clients.pixabay_web import PixabayWebClient
from .clients.unsplash import UnsplashClient
from .clients.unsplash_web import UnsplashWebClient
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
from .factory import (
    PROVIDER_ENTRY_POINT_GROUP,
    ClientFactory,
    ProviderSearchOutcome,
    ProviderSearchStatus,
)
from .models import StockImage
from .pagination import (
    PaginatedResult,
    PaginationMetadata,
    decode_cursor,
    encode_cursor,
    normalize_pagination,
)
from .provider import (
    HTTPProviderClient,
    ProviderAuth,
    ProviderClient,
    SearchPage,
    SearchRequest,
)
from .rate_limit import (
    AdaptiveRateLimiter,
    RateLimitInfo,
)

__version__ = "0.4.0"

__all__ = [
    "StockImage",
    "BaseFetcher",
    "ClientFactory",
    "ProviderSearchOutcome",
    "ProviderSearchStatus",
    "PROVIDER_ENTRY_POINT_GROUP",
    "ProviderAuth",
    "ProviderClient",
    "HTTPProviderClient",
    "SearchRequest",
    "SearchPage",
    "FlickrClient",
    "OpenverseClient",
    "PexelsClient",
    "PexelsWebClient",
    "PexelsVideo",
    "PixabayClient",
    "PixabayWebClient",
    "UnsplashClient",
    "UnsplashWebClient",
    "WikimediaClient",
    "CacheConfig",
    "BaseCache",
    "MemoryCache",
    "DiskCache",
    "PaginatedResult",
    "PaginationMetadata",
    "encode_cursor",
    "decode_cursor",
    "normalize_pagination",
    "RateLimitInfo",
    "AdaptiveRateLimiter",
    "StockFetcherError",
    "APIConnectionError",
    "RateLimitExceededError",
    "AuthenticationError",
    "MissingCredentialsError",
    "WebSearchBlockedError",
    "ProviderNotFoundError",
    "ProviderPluginError",
    "__version__",
]
