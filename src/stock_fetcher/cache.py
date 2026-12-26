import hashlib
import json
import os
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Tuple
from urllib.request import parse_http_list


@dataclass
class CacheConfig:
    """Configuration options for response caching."""

    enabled: bool = True
    backend: str = "memory"  # 'memory' or 'disk'
    default_ttl: int = 3600  # Default 1 hour TTL
    cache_dir: Optional[str] = (
        None  # Defaults to ~/.cache/stock-fetcher if backend is 'disk'
    )


class BaseCache(ABC):
    """Abstract base class for response caching implementations."""

    @abstractmethod
    def get(self, key: str) -> Optional[List[Dict[str, Any]]]:
        """Retrieve cached records for the given key, or None if missing or expired."""
        pass

    @abstractmethod
    def set(
        self, key: str, data: List[Dict[str, Any]], ttl: Optional[int] = None
    ) -> None:
        """Store records under the given key with an optional TTL in seconds."""
        pass

    @abstractmethod
    def clear(self) -> None:
        """Flush all cached records."""
        pass


class MemoryCache(BaseCache):
    """Thread-safe in-memory cache with TTL expiration."""

    def __init__(self, default_ttl: int = 3600):
        self.default_ttl = default_ttl
        self._store: Dict[str, Tuple[List[Dict[str, Any]], float]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[List[Dict[str, Any]]]:
        with self._lock:
            entry = self._store.get(key)
            if not entry:
                return None
            data, expires_at = entry
            if time.time() >= expires_at:
                del self._store[key]
                return None
            return [dict(item) for item in data]

    def set(
        self, key: str, data: List[Dict[str, Any]], ttl: Optional[int] = None
    ) -> None:
        duration = ttl if (ttl is not None and ttl > 0) else self.default_ttl
        expires_at = time.time() + duration
        with self._lock:
            self._store[key] = ([dict(item) for item in data], expires_at)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


class DiskCache(BaseCache):
    """Persistent on-disk cache with TTL expiration."""

    def __init__(self, cache_dir: Optional[str] = None, default_ttl: int = 3600):
        self.default_ttl = default_ttl
        if cache_dir:
            self.cache_dir = os.path.abspath(cache_dir)
        else:
            home = os.path.expanduser("~")
            self.cache_dir = os.path.join(home, ".cache", "stock-fetcher")
        os.makedirs(self.cache_dir, exist_ok=True)
        try:
            os.chmod(self.cache_dir, 0o700)
        except OSError:
            pass
        self._lock = threading.Lock()

    def _file_path_for_key(self, key: str) -> str:
        hashed = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return os.path.join(self.cache_dir, f"{hashed}.json")

    def get(self, key: str) -> Optional[List[Dict[str, Any]]]:
        path = self._file_path_for_key(key)
        if not os.path.exists(path):
            return None

        with self._lock:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    payload = json.load(f)
                if time.time() >= payload.get("expires_at", 0):
                    try:
                        os.remove(path)
                    except OSError:
                        pass
                    return None
                data = payload.get("data")
                return data if isinstance(data, list) else None
            except (json.JSONDecodeError, OSError):
                return None

    def set(
        self, key: str, data: List[Dict[str, Any]], ttl: Optional[int] = None
    ) -> None:
        duration = ttl if (ttl is not None and ttl > 0) else self.default_ttl
        expires_at = time.time() + duration
        payload = {
            "key": key,
            "expires_at": expires_at,
            "data": [dict(item) for item in data],
        }

        path = self._file_path_for_key(key)
        tmp_path = f"{path}.tmp.{os.getpid()}"

        with self._lock:
            try:
                with open(tmp_path, "w", encoding="utf-8") as f:
                    try:
                        os.chmod(tmp_path, 0o600)
                    except OSError:
                        pass
                    json.dump(payload, f)
                os.replace(tmp_path, path)
            except OSError:
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass

    def clear(self) -> None:
        with self._lock:
            if not os.path.exists(self.cache_dir):
                return
            for entry in os.listdir(self.cache_dir):
                if entry.endswith(".json"):
                    try:
                        os.remove(os.path.join(self.cache_dir, entry))
                    except OSError:
                        pass


def build_cache_key(provider: str, term: str, limit: int, page: int = 1) -> str:
    """Generate a deterministic key in the legacy provider-term-limit format."""
    base = f"{provider.lower().strip()}:{term.lower().strip()}:{limit}"
    if page and page > 1:
        return f"{base}:p{page}"
    return base


def _parse_delta_seconds(value: str) -> Optional[int]:
    if not value.isascii() or not value.isdecimal():
        return None
    # Bound the conversion and keep expiration timestamps representable.
    digits = value.lstrip("0")
    return 2**31 if len(digits) > 10 else min(int(digits or "0"), 2**31)


def parse_cache_control_ttl(headers: Optional[Mapping[str, str]]) -> Optional[int]:
    """Return remaining cache seconds, 0 to skip storage, or None for the default."""
    if not headers:
        return None

    cache_control = ",".join(
        str(value) for name, value in headers.items() if name.lower() == "cache-control"
    )
    max_age = None
    for directive in parse_http_list(cache_control):
        name, _, value = directive.partition("=")
        name = name.strip().lower()
        # This cache cannot revalidate no-cache responses.
        if name in {"no-store", "no-cache"}:
            return 0
        if name == "max-age":
            if max_age is not None:
                return 0
            value = value.strip()
            if value.startswith('"') and value.endswith('"'):
                value = value[1:-1]
            max_age = _parse_delta_seconds(value)
            if max_age is None:
                return 0

    if max_age is None:
        return None
    age = next(
        (str(value) for name, value in headers.items() if name.lower() == "age"), ""
    )
    first_age = age.split(",", 1)[0].strip()
    return max(0, max_age - (_parse_delta_seconds(first_age) or 0))


def get_cache_instance(config: Optional[CacheConfig]) -> Optional[BaseCache]:
    """Instantiate a cache provider based on CacheConfig."""
    if not config or not config.enabled:
        return None
    if config.backend == "disk":
        return DiskCache(cache_dir=config.cache_dir, default_ttl=config.default_ttl)
    return MemoryCache(default_ttl=config.default_ttl)
