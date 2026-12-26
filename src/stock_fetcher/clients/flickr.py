import json
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from ..cache import BaseCache
from ..models import StockImage
from ..provider import HTTPProviderClient, SearchRequest
from ._web import tag_str

_FLICKR_LICENSES: Dict[int, Tuple[str, str]] = {
    1: ("CC BY-NC-SA 2.0", "https://creativecommons.org/licenses/by-nc-sa/2.0/"),
    2: ("CC BY-NC 2.0", "https://creativecommons.org/licenses/by-nc/2.0/"),
    3: ("CC BY-NC-ND 2.0", "https://creativecommons.org/licenses/by-nc-nd/2.0/"),
    4: ("CC BY 2.0", "https://creativecommons.org/licenses/by/2.0/"),
    5: ("CC BY-SA 2.0", "https://creativecommons.org/licenses/by-sa/2.0/"),
    6: ("CC BY-ND 2.0", "https://creativecommons.org/licenses/by-nd/2.0/"),
    7: ("No known copyright restrictions", "https://www.flickr.com/commons/usage/"),
    8: ("United States Government Work", "https://www.usa.gov/government-copyright"),
    9: ("CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/"),
    10: (
        "Public Domain Mark 1.0",
        "https://creativecommons.org/publicdomain/mark/1.0/",
    ),
    11: ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"),
    12: ("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/"),
    13: ("CC BY-ND 4.0", "https://creativecommons.org/licenses/by-nd/4.0/"),
    14: ("CC BY-NC 4.0", "https://creativecommons.org/licenses/by-nc/4.0/"),
    15: ("CC BY-NC-SA 4.0", "https://creativecommons.org/licenses/by-nc-sa/4.0/"),
    16: ("CC BY-NC-ND 4.0", "https://creativecommons.org/licenses/by-nc-nd/4.0/"),
}


def _extract_model_export_metadata(html_text: str) -> Dict[str, Dict[str, Any]]:
    """Extract per-photo license and author metadata from Flickr's embedded modelExport JSON."""
    match = re.search(r"modelExport\s*:\s*\{", html_text)
    if not match:
        return {}

    start = match.end() - 1
    try:
        payload, _ = json.JSONDecoder().raw_decode(html_text, start)
    except ValueError:
        return {}

    if not isinstance(payload, dict):
        return {}

    main = payload.get("main")
    if not isinstance(main, dict):
        return {}

    models = main.get("search-photos-lite-models")
    if not isinstance(models, list):
        return {}

    metadata: Dict[str, Dict[str, Any]] = {}
    for entry in models:
        if not isinstance(entry, dict):
            continue
        model_data = entry.get("data", entry)
        if not isinstance(model_data, dict):
            continue
        photos = model_data.get("photos")
        if not isinstance(photos, dict):
            continue
        photos_data = photos.get("data", photos)
        if not isinstance(photos_data, dict):
            continue
        items = photos_data.get("_data")
        if not isinstance(items, list):
            continue

        for item in items:
            if not isinstance(item, dict):
                continue
            photo = item.get("data", item)
            if not isinstance(photo, dict):
                continue
            raw_id = photo.get("id")
            if raw_id is None:
                continue
            photo_id = str(raw_id)

            raw_license = photo.get("license")
            license_id: Optional[int] = None
            if isinstance(raw_license, int) and not isinstance(raw_license, bool):
                license_id = raw_license
            elif isinstance(raw_license, str) and raw_license.isdigit():
                license_id = int(raw_license)

            license_name, license_url = (
                _FLICKR_LICENSES.get(license_id, (None, None))
                if license_id is not None
                else (None, None)
            )

            realname = photo.get("realname")
            username = photo.get("username")
            author = (
                realname.strip()
                if isinstance(realname, str) and realname.strip()
                else None
            ) or (
                username.strip()
                if isinstance(username, str) and username.strip()
                else None
            )
            title = photo.get("title")
            clean_title = title.strip() if isinstance(title, str) else ""

            metadata[photo_id] = {
                "license_id": license_id,
                "license": license_name,
                "license_url": license_url,
                "author": author,
                "title": clean_title,
            }

    return metadata


def _normalize_flickr_url(raw_url: str) -> str:
    """Ensure Flickr image URLs have a valid https scheme."""
    if not raw_url:
        return ""
    if raw_url.startswith("//"):
        return f"https:{raw_url}"
    if raw_url.startswith("http://") or raw_url.startswith("https://"):
        return raw_url
    return f"https://{raw_url.lstrip('/')}"


class FlickrClient(HTTPProviderClient):
    """Client for scraping Creative Commons licensed images from Flickr."""

    name = "flickr"
    display_name = "Flickr"
    access_mode = "HTML Scraper"

    _cache_uses_api_key = False
    _pagination_max_limit = 50

    def __init__(self, api_key: str = "", cache: Optional[BaseCache] = None):
        super().__init__(api_key=api_key, cache=cache)
        from .. import __version__

        self.base_url = "https://www.flickr.com/search/"
        self.headers = {
            "User-Agent": f"Mozilla/5.0 (compatible; StockFetcher/{__version__})"
        }

    def _parse_html(self, html_text: str, limit: int) -> List[StockImage]:
        soup = BeautifulSoup(html_text, "html.parser")
        metadata_by_id = _extract_model_export_metadata(html_text)
        images: List[StockImage] = []

        for img in soup.find_all("img"):
            src = tag_str(img, "src")
            if not src:
                continue

            normalized_src = _normalize_flickr_url(src)
            parsed_src = urlparse(normalized_src)
            hostname = (parsed_src.hostname or "").lower()
            if hostname == "staticflickr.com" or hostname.endswith(".staticflickr.com"):
                hi_res = re.sub(r"_[a-z]\.jpg", "_b.jpg", normalized_src)
                img_id = hi_res.split("/")[-1].split("_")[0]

                if any(existing.id == img_id for existing in images):
                    continue

                meta = metadata_by_id.get(img_id, {})
                author = meta.get("author")
                license_name = meta.get("license")
                license_url = meta.get("license_url")
                if author and license_name:
                    attribution: Optional[str] = (
                        f"Photo by {author} on Flickr ({license_name})"
                    )
                elif author:
                    attribution = f"Photo by {author} on Flickr"
                else:
                    attribution = None

                extra: Dict[str, Any] = {}
                if meta.get("license_id") is not None:
                    extra["license_id"] = meta["license_id"]

                images.append(
                    StockImage(
                        id=img_id,
                        source="flickr",
                        url_page=f"https://www.flickr.com/photo.gne?id={img_id}",
                        url_original=hi_res,
                        url_thumb=normalized_src,
                        title=(tag_str(img, "alt") or "").strip()
                        or meta.get("title")
                        or "",
                        author=author,
                        license=license_name,
                        license_url=license_url,
                        attribution=attribution,
                        extra=extra,
                    )
                )

                if len(images) >= limit:
                    break

        return images

    def build_request(self, query: SearchRequest) -> Tuple[str, Dict[str, Any]]:
        """Build the Flickr search request."""
        params = {
            "text": query.term,
            "license": "4,5,6,9,10",
            "page": query.page,
        }
        return self.base_url, {"params": params}

    def parse_response(
        self, response: httpx.Response, query: SearchRequest
    ) -> List[StockImage]:
        """Parse the Flickr search results."""
        return self._parse_html(response.text, query.limit)

    def client_headers(self, query: SearchRequest) -> Dict[str, str]:
        """Return the default provider headers for the request."""
        return self.headers
