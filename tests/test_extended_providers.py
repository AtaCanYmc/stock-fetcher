import asyncio
import json
import os
import sys
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

# Ensure src takes precedence over installed packages
sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
)

# Mock dependencies if running in a bare runner
for mod in (
    "httpx",
    "bs4",
    "requests",
    "typer",
    "rich",
    "rich.console",
    "rich.table",
    "rich.panel",
    "rich.progress",
):
    if mod not in sys.modules:
        try:
            __import__(mod)
        except ModuleNotFoundError:
            sys.modules[mod] = MagicMock()

from stock_fetcher import (
    AdaptiveRateLimiter,
    APIConnectionError,
    ClientFactory,
    MemoryCache,
    RateLimitExceededError,
    StockImage,
    __version__,
)
from stock_fetcher.clients.flickr import FlickrClient
from stock_fetcher.clients.openverse import OpenverseClient
from stock_fetcher.clients.wikimedia import WikimediaClient


class ExtendedProvidersTest(unittest.TestCase):
    """Test suite for Wikimedia Commons and Openverse client integrations."""

    def setUp(self):
        self.wiki_client = WikimediaClient()
        self.openverse_client = OpenverseClient(api_key="ov_secret_key_123")

    def test_provider_registration(self):
        """Verify new providers are properly registered in ClientFactory."""
        self.assertIn("wikimedia", ClientFactory._clients)
        self.assertIn("openverse", ClientFactory._clients)

        wiki = ClientFactory.get("wikimedia")
        self.assertIsInstance(wiki, WikimediaClient)
        self.assertEqual(wiki.name, "wikimedia")

        ov = ClientFactory.get("openverse")
        self.assertIsInstance(ov, OpenverseClient)
        self.assertEqual(ov.name, "openverse")

    def test_wikimedia_payload_parsing(self):
        """Verify Wikimedia MediaWiki response payload parses into StockImage models."""
        sample_payload = {
            "query": {
                "pages": [
                    {
                        "pageid": 1049281,
                        "title": "File:Matterhorn Sunrise Panorama.jpg",
                        "imageinfo": [
                            {
                                "url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Matterhorn.jpg",
                                "descriptionurl": "https://commons.wikimedia.org/wiki/File:Matterhorn.jpg",
                                "thumburl": "https://thumb.wikimedia.org/thumb/Matterhorn.jpg/400px.jpg",
                                "width": 4000,
                                "height": 2500,
                                "size": 3450123,
                                "mime": "image/jpeg",
                                "extmetadata": {
                                    "Artist": {
                                        "value": '<a href="https://example.com">Hans Muster</a>'
                                    },
                                    "LicenseShortName": {"value": "CC BY-SA 4.0"},
                                },
                            }
                        ],
                    }
                ]
            }
        }

        images = self.wiki_client._parse_payload(sample_payload)
        self.assertEqual(len(images), 1)
        img = images[0]
        self.assertEqual(img.source, "wikimedia")
        self.assertEqual(img.id, "1049281")
        self.assertEqual(img.title, "Matterhorn Sunrise Panorama.jpg")
        self.assertEqual(img.author, "Hans Muster")
        self.assertEqual(img.width, 4000)
        self.assertEqual(img.height, 2500)
        self.assertEqual(img.extra.get("license"), "CC BY-SA 4.0")
        self.assertEqual(img.extra.get("mime"), "image/jpeg")
        self.assertEqual(
            img.url_original,
            "https://upload.wikimedia.org/wikipedia/commons/a/a1/Matterhorn.jpg",
        )
        self.assertEqual(
            img.url_thumb,
            "https://thumb.wikimedia.org/thumb/Matterhorn.jpg/400px.jpg",
        )

    def test_openverse_payload_parsing(self):
        """Verify Openverse JSON payload parses into StockImage models."""
        sample_payload = {
            "results": [
                {
                    "id": "abc-123-def",
                    "title": "Dolomite Alpine Ridge",
                    "foreign_landing_url": "https://openverse.org/image/abc-123-def",
                    "url": "https://images.example.com/original.jpg",
                    "thumbnail": "https://images.example.com/thumb.jpg",
                    "creator": "Elena Rostova",
                    "width": 1920,
                    "height": 1080,
                    "license": "cc0",
                    "license_version": "1.0",
                    "provider": "flickr",
                    "attribution": "Dolomite by Elena Rostova (CC0)",
                }
            ]
        }

        images = self.openverse_client._parse_payload(sample_payload)
        self.assertEqual(len(images), 1)
        img = images[0]
        self.assertEqual(img.source, "openverse")
        self.assertEqual(img.id, "abc-123-def")
        self.assertEqual(img.title, "Dolomite Alpine Ridge")
        self.assertEqual(img.author, "Elena Rostova")
        self.assertEqual(img.width, 1920)
        self.assertEqual(img.height, 1080)
        self.assertEqual(img.extra.get("license"), "cc0")
        self.assertEqual(img.url_original, "https://images.example.com/original.jpg")
        self.assertEqual(img.url_thumb, "https://images.example.com/thumb.jpg")

    def test_openverse_headers_with_and_without_key(self):
        """Verify Openverse authorization headers are applied conditionally."""
        client_with_key = OpenverseClient(api_key="secret_token")
        headers = client_with_key._get_headers()
        self.assertEqual(headers["Authorization"], "Bearer secret_token")

        client_without_key = OpenverseClient()
        headers_no_key = client_without_key._get_headers()
        self.assertNotIn("Authorization", headers_no_key)

    def test_openverse_error_masking(self):
        """Ensure API tokens are masked in Openverse error messages."""
        exc = Exception("HTTP 401 Unauthorized for token ov_secret_key_123 on api")
        masked = self.openverse_client._mask_error(exc)
        self.assertNotIn("ov_secret_key_123", masked)
        self.assertIn("***", masked)

    def test_caching_layer_integration(self):
        """Verify both clients honor the caching layer."""
        cache = MemoryCache()
        client = WikimediaClient(cache=cache)

        # Populate cache directly
        mock_image = StockImage(
            id="cached-99",
            source="wikimedia",
            url_page="https://commons.wikimedia.org/wiki/File:Test.jpg",
            url_original="https://upload.wikimedia.org/test.jpg",
            title="Cached Test",
        )
        client._save_cached_results("mountain", 5, [mock_image], headers={}, offset=0)

        cached_images = client.search("mountain", limit=5)
        self.assertEqual(len(cached_images), 1)
        self.assertEqual(cached_images[0].id, "cached-99")

    @patch("httpx.Client.get")
    def test_wikimedia_sync_search(self, mock_get):
        """Test synchronous search for WikimediaClient."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.headers = {"Cache-Control": "max-age=1800"}
        mock_resp.json.return_value = {
            "query": {
                "pages": [
                    {
                        "pageid": 55,
                        "title": "File:Test.jpg",
                        "imageinfo": [
                            {
                                "url": "https://upload.wikimedia.org/test.jpg",
                                "thumburl": "https://thumb.wikimedia.org/test.jpg",
                            }
                        ],
                    }
                ]
            }
        }
        mock_get.return_value = mock_resp

        results = self.wiki_client.search("alps", limit=1)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].id, "55")

    def test_async_search_extended_providers(self):
        """Test asynchronous asearch for both Wikimedia and Openverse."""

        async def run_test():
            mock_wiki_resp = MagicMock()
            mock_wiki_resp.status_code = 200
            mock_wiki_resp.headers = {}
            mock_wiki_resp.json.return_value = {
                "query": {
                    "pages": [
                        {
                            "pageid": 101,
                            "title": "File:AsyncWiki.jpg",
                            "imageinfo": [{"url": "https://wiki.org/async.jpg"}],
                        }
                    ]
                }
            }

            mock_ov_resp = MagicMock()
            mock_ov_resp.status_code = 200
            mock_ov_resp.headers = {}
            mock_ov_resp.json.return_value = {
                "results": [
                    {
                        "id": "async-ov-202",
                        "title": "Async Openverse",
                        "url": "https://openverse.org/async.jpg",
                    }
                ]
            }

            with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
                mock_get.return_value = mock_wiki_resp
                wiki_res = await self.wiki_client.asearch("nordic", limit=2)
                self.assertEqual(len(wiki_res), 1)
                self.assertEqual(wiki_res[0].id, "101")

                mock_get.return_value = mock_ov_resp
                ov_res = await self.openverse_client.asearch("nordic", limit=2)
                self.assertEqual(len(ov_res), 1)
                self.assertEqual(ov_res[0].id, "async-ov-202")

        asyncio.run(run_test())

    def test_wikimedia_sorts_results_by_index_rank(self):
        """Verify Wikimedia results are ordered by MediaWiki search index rank."""
        payload = {
            "query": {
                "pages": [
                    {
                        "pageid": 30,
                        "index": 3,
                        "title": "File:Third.jpg",
                        "imageinfo": [{"url": "https://upload.wikimedia.org/3.jpg"}],
                    },
                    {
                        "pageid": 99,
                        "title": "File:Unranked.jpg",
                        "imageinfo": [{"url": "https://upload.wikimedia.org/99.jpg"}],
                    },
                    {
                        "pageid": 10,
                        "index": 1,
                        "title": "File:First.jpg",
                        "imageinfo": [{"url": "https://upload.wikimedia.org/1.jpg"}],
                    },
                    {
                        "pageid": 20,
                        "index": 2,
                        "title": "File:Second.jpg",
                        "imageinfo": [{"url": "https://upload.wikimedia.org/2.jpg"}],
                    },
                ]
            }
        }
        images = self.wiki_client._parse_payload(payload)
        self.assertEqual([img.id for img in images], ["10", "20", "30", "99"])

    def test_wikimedia_requests_mime_iiprop(self):
        """Verify Wikimedia build_request asks for mime in iiprop."""
        from stock_fetcher.provider import SearchRequest

        _, kwargs = self.wiki_client.build_request(
            SearchRequest(term="alps", limit=5, page=1, offset=0, api_key="")
        )
        iiprop = kwargs["params"]["iiprop"].split("|")
        self.assertIn("mime", iiprop)

    @patch("httpx.Client.get")
    def test_wikimedia_sync_retries_cirrussearch_busy(self, mock_get):
        """Verify sync Wikimedia search retries HTTP 200 cirrussearch-too-busy-error."""
        busy_resp = MagicMock()
        busy_resp.status_code = 200
        busy_resp.headers = {}
        busy_resp.json.return_value = {
            "error": {
                "code": "cirrussearch-too-busy-error",
                "info": "Search is currently too busy. Please try again later.",
            }
        }
        ok_resp = MagicMock()
        ok_resp.status_code = 200
        ok_resp.headers = {}
        ok_resp.json.return_value = {
            "query": {
                "pages": [
                    {
                        "pageid": 77,
                        "index": 1,
                        "title": "File:Recovered.jpg",
                        "imageinfo": [
                            {
                                "url": "https://upload.wikimedia.org/recovered.jpg",
                                "mime": "image/jpeg",
                            }
                        ],
                    }
                ]
            }
        }
        mock_get.side_effect = [busy_resp, ok_resp]

        client = WikimediaClient()
        client.rate_limiter = AdaptiveRateLimiter(
            base_delay=0.0, max_delay=0.0, max_retries=2
        )
        results = client.search("alps", limit=1)
        self.assertEqual(mock_get.call_count, 2)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].id, "77")

    @patch("httpx.Client.get")
    def test_wikimedia_sync_busy_exhausted_and_non_busy_not_retried(self, mock_get):
        """Verify persistent busy error raises RateLimitExceededError and other errors do not retry."""
        busy_resp = MagicMock()
        busy_resp.status_code = 200
        busy_resp.headers = {}
        busy_resp.json.return_value = {
            "error": {"code": "cirrussearch-too-busy-error", "info": "Too busy"}
        }
        mock_get.return_value = busy_resp

        client = WikimediaClient()
        client.rate_limiter = AdaptiveRateLimiter(
            base_delay=0.0, max_delay=0.0, max_retries=2
        )
        with self.assertRaises(RateLimitExceededError):
            client.search("alps", limit=1)
        self.assertEqual(mock_get.call_count, 3)

        mock_get.reset_mock()
        other_err = MagicMock()
        other_err.status_code = 200
        other_err.headers = {}
        other_err.json.return_value = {
            "error": {"code": "badtitle", "info": "Invalid title"}
        }
        mock_get.return_value = other_err

        with self.assertRaises(APIConnectionError):
            client.search("alps", limit=1)
        self.assertEqual(mock_get.call_count, 1)

    def test_wikimedia_async_retries_cirrussearch_busy(self):
        """Verify async Wikimedia search retries HTTP 200 cirrussearch-too-busy-error."""

        async def run_test():
            busy_resp = MagicMock()
            busy_resp.status_code = 200
            busy_resp.headers = {}
            busy_resp.json.return_value = {
                "error": {"code": "cirrussearch-too-busy-error", "info": "Too busy"}
            }
            ok_resp = MagicMock()
            ok_resp.status_code = 200
            ok_resp.headers = {}
            ok_resp.json.return_value = {
                "query": {
                    "pages": [
                        {
                            "pageid": 88,
                            "index": 1,
                            "title": "File:AsyncRecovered.jpg",
                            "imageinfo": [
                                {"url": "https://upload.wikimedia.org/async.jpg"}
                            ],
                        }
                    ]
                }
            }

            client = WikimediaClient()
            client.rate_limiter = AdaptiveRateLimiter(
                base_delay=0.0, max_delay=0.0, max_retries=2
            )
            with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
                mock_get.side_effect = [busy_resp, ok_resp]
                results = await client.asearch("alps", limit=1)
                self.assertEqual(mock_get.call_count, 2)
                self.assertEqual(len(results), 1)
                self.assertEqual(results[0].id, "88")

                mock_get.reset_mock()
                mock_get.side_effect = None
                mock_get.return_value = busy_resp
                with self.assertRaises(RateLimitExceededError):
                    await client.asearch("alps", limit=1)
                self.assertEqual(mock_get.call_count, 3)

        asyncio.run(run_test())

    def test_flickr_extracts_license_and_author_from_model_export(self):
        """Verify FlickrClient reads license, license_url, author, and attribution from modelExport."""
        model_export = {
            "main": {
                "search-photos-lite-models": [
                    {
                        "data": {
                            "photos": {
                                "data": {
                                    "_data": [
                                        {
                                            "data": {
                                                "id": "16518562101",
                                                "title": "Alps Morning",
                                                "license": 4,
                                                "realname": "Breton Marie",
                                                "username": "bretonne0071",
                                            }
                                        },
                                        {
                                            "data": {
                                                "id": "4302804298",
                                                "title": "Alpine Ridge",
                                                "license": 9,
                                                "realname": None,
                                                "username": "jo.sau",
                                            }
                                        },
                                    ]
                                }
                            }
                        }
                    }
                ]
            }
        }
        html = (
            "<html><head><script>"
            f"root.YUI_config.flickr.appContext = {{ modelExport: {json.dumps(model_export)},\n }};"
            "</script></head><body>"
            '<img src="//live.staticflickr.com/7450/16518562101_077cb9e2cf_n.jpg" alt="Alps" />'
            '<img src="//live.staticflickr.com/2619/4302804298_abcdef1234_n.jpg" alt="" />'
            "</body></html>"
        )
        client = FlickrClient()
        results = client._parse_html(html, limit=5)
        self.assertEqual(len(results), 2)

        first = results[0]
        self.assertEqual(first.id, "16518562101")
        self.assertEqual(first.author, "Breton Marie")
        self.assertEqual(first.license, "CC BY 2.0")
        self.assertEqual(
            first.license_url, "https://creativecommons.org/licenses/by/2.0/"
        )
        self.assertEqual(
            first.attribution, "Photo by Breton Marie on Flickr (CC BY 2.0)"
        )
        self.assertEqual(first.extra.get("license_id"), 4)

        second = results[1]
        self.assertEqual(second.id, "4302804298")
        self.assertEqual(second.title, "Alpine Ridge")
        self.assertEqual(second.author, "jo.sau")
        self.assertEqual(second.license, "CC0 1.0")
        self.assertEqual(
            second.license_url, "https://creativecommons.org/publicdomain/zero/1.0/"
        )
        self.assertEqual(second.attribution, "Photo by jo.sau on Flickr (CC0 1.0)")
        self.assertEqual(second.extra.get("license_id"), 9)

    def test_flickr_handles_malformed_model_export_gracefully(self):
        """Verify FlickrClient falls back to None metadata when modelExport is invalid."""
        html = (
            "<html><head><script>modelExport: {not valid json</script></head><body>"
            '<img src="//live.staticflickr.com/65535/5123456789_abcdef1234_m.jpg" alt="Alps" />'
            "</body></html>"
        )
        results = FlickrClient()._parse_html(html, limit=5)
        self.assertEqual(len(results), 1)
        self.assertIsNone(results[0].author)
        self.assertIsNone(results[0].license)
        self.assertIsNone(results[0].license_url)
        self.assertIsNone(results[0].attribution)

    def test_clients_use_package_version_in_user_agent(self):
        """Verify Wikimedia, Openverse, and Flickr User-Agent headers use __version__."""
        wiki_ua = WikimediaClient().headers["User-Agent"]
        ov_ua = OpenverseClient()._get_headers()["User-Agent"]
        flickr_ua = FlickrClient().headers["User-Agent"]

        for ua in (wiki_ua, ov_ua, flickr_ua):
            self.assertIn(__version__, ua)
            self.assertNotIn("0.3.0", ua)


if __name__ == "__main__":
    unittest.main()
