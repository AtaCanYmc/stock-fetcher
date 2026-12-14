import base64
import json
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Tuple

from .models import StockImage


def encode_cursor(page: int, offset: int = 0) -> str:
    """Encode page and offset into an opaque, deterministic URL-safe cursor string.

    Args:
        page: 1-indexed page number.
        offset: 0-indexed item offset.

    Returns:
        str: Base64-encoded URL-safe cursor.
    """
    safe_page = max(1, int(page))
    safe_offset = max(0, int(offset))
    payload = json.dumps(
        {"page": safe_page, "offset": safe_offset}, separators=(",", ":")
    )
    return base64.urlsafe_b64encode(payload.encode("utf-8")).decode("utf-8").rstrip("=")


def decode_cursor(cursor: Optional[str]) -> Tuple[int, int]:
    """Decode a cursor string into (page, offset).

    Supports base64 cursors and legacy page strings such as ``"2"`` and ``"p2"``.

    Args:
        cursor: Opaque cursor string or None.

    Returns:
        Tuple[int, int]: Tuple of (page, offset). Defaults to (1, 0) if invalid.
    """
    if not cursor or not isinstance(cursor, str):
        return 1, 0

    clean_cursor = cursor.strip()
    if not clean_cursor or len(clean_cursor) > 1024:
        return 1, 0

    try:
        # Legacy plain page strings, optionally prefixed with p.
        page_text = clean_cursor[1:] if clean_cursor[0].lower() == "p" else clean_cursor
        if page_text.isdecimal():
            return max(1, int(page_text)), 0

        # Add required padding
        padding = "=" * (-len(clean_cursor) % 4)
        decoded_bytes = base64.b64decode(
            clean_cursor + padding, altchars=b"-_", validate=True
        )
        data = json.loads(decoded_bytes.decode("utf-8"))
        if isinstance(data, dict):
            page = max(1, int(data.get("page", 1)))
            offset = max(0, int(data.get("offset", 0)))
            return page, offset
    except (TypeError, ValueError, OverflowError):
        pass

    return 1, 0


def _clamp_limit(limit: int, max_limit: int) -> int:
    try:
        requested_limit = int(limit)
    except (TypeError, ValueError, OverflowError):
        requested_limit = 15
    return max(1, min(requested_limit, max_limit))


def normalize_pagination(
    limit: int,
    page: Optional[int] = None,
    offset: Optional[int] = None,
    cursor: Optional[str] = None,
    max_limit: int = 100,
) -> Tuple[int, int, int]:
    """Normalize and reconcile limit, page, and offset across heterogeneous provider semantics.

    Args:
        limit: Desired number of results.
        page: 1-indexed page number if directly specified.
        offset: 0-indexed item offset if directly specified.
        cursor: Opaque cursor string if provided.
        max_limit: Maximum allowed limit ceiling.

    Returns:
        Tuple[int, int, int]: (clamped_limit, normalized_page, normalized_offset)
    """
    clamped_limit = _clamp_limit(limit, max_limit)

    # 1. Cursor takes precedence if provided
    if cursor:
        cur_page, cur_offset = decode_cursor(cursor)
        # If offset was not recorded, derive from page
        if cur_offset == 0 and cur_page > 1:
            cur_offset = (cur_page - 1) * clamped_limit
        return clamped_limit, cur_page, cur_offset

    # 2. Direct offset specified
    if offset is not None:
        try:
            safe_offset = max(0, int(offset))
            derived_page = (safe_offset // clamped_limit) + 1
            return clamped_limit, derived_page, safe_offset
        except (TypeError, ValueError, OverflowError):
            pass

    # 3. Direct page specified
    if page is not None:
        try:
            safe_page = max(1, int(page))
            derived_offset = (safe_page - 1) * clamped_limit
            return clamped_limit, safe_page, derived_offset
        except (TypeError, ValueError, OverflowError):
            pass

    # Default to first page
    return clamped_limit, 1, 0


def build_next_cursor(
    page: int,
    limit: int,
    returned_count: int,
    offset: int = 0,
) -> Optional[str]:
    """Advance by the requested window when the provider returned a full page."""
    if returned_count < limit:
        return None
    next_page = max(1, page) + 1
    next_offset = max(0, offset) + limit
    return encode_cursor(page=next_page, offset=next_offset)


def build_prev_cursor(
    page: int,
    limit: int,
    offset: int = 0,
) -> Optional[str]:
    """Move back by a search window, or return None at the start of the results."""
    if page <= 1 and offset <= 0:
        return None
    prev_page = max(1, page - 1)
    prev_offset = max(0, offset - limit)
    return encode_cursor(page=prev_page, offset=prev_offset)


@dataclass
class PaginationMetadata:
    """Describe the effective search window and the actual number of results.

    A full window yields a next cursor even when the next request is empty.
    """

    page: int
    offset: int
    limit: int
    count: int
    has_more: bool
    next_cursor: Optional[str] = None
    prev_cursor: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PaginatedResult:
    """Container wrapping search results alongside deterministic pagination metadata."""

    items: List[StockImage]
    pagination: PaginationMetadata

    def to_dict(self) -> Dict[str, Any]:
        return {
            "items": [item.to_dict() for item in self.items],
            "pagination": self.pagination.to_dict(),
        }
