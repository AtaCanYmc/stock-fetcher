import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from stock_fetcher import OpenverseClient, WikimediaClient
from stock_fetcher.cache import (
    DiskCache,
    MemoryCache,
    build_cache_key,
    parse_cache_control_ttl,
)
from stock_fetcher.pagination import encode_cursor


class CacheTest(unittest.TestCase):
    def test_cache_key_generation(self):
        key = build_cache_key("Pixabay", "  Forest  ", 5)
        self.assertEqual(key, "pixabay:forest:5")

    def test_parse_cache_control_ttl(self):
        self.assertEqual(
            parse_cache_control_ttl({"cache-control": "public, max-age=3600"}), 3600
        )
        self.assertEqual(
            parse_cache_control_ttl({"Cache-Control": "max-age=120, must-revalidate"}),
            120,
        )
        self.assertEqual(parse_cache_control_ttl({"cache-control": "no-store"}), 0)
        self.assertIsNone(parse_cache_control_ttl({}))

    def test_memory_cache_ttl_and_expiry(self):
        cache = MemoryCache(default_ttl=1)
        test_data = [{"id": "1", "source": "test"}]

        with patch("stock_fetcher.cache.time.time", return_value=100) as clock:
            cache.set("key1", test_data, ttl=1)
            self.assertEqual(cache.get("key1"), test_data)
            clock.return_value = 101
            self.assertIsNone(cache.get("key1"))

    def test_disk_cache_persistence_and_clear(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            cache = DiskCache(cache_dir=tmp_dir, default_ttl=3600)
            test_data = [{"id": "100", "source": "flickr"}]

            cache.set("flickr:cars:2", test_data)
            retrieved = cache.get("flickr:cars:2")
            self.assertEqual(retrieved, test_data)

            # Test cache clear
            cache.clear()
            self.assertIsNone(cache.get("flickr:cars:2"))

    def test_cache_control_edge_cases(self):
        cases = [
            ([("cAcHe-CoNtRoL", 'public, MAX-AGE = "0042"'), ("aGe", "2")], 40),
            ([("Cache-Control", "max-age=30"), ("cache-control", "NO-STORE")], 0),
            ([("Cache-Control", 'max-age=30, no-cache="ETag, Date"')], 0),
            ([("Cache-Control", 'extension="a, no-store", max-age=30')], 30),
            ([("Cache-Control", "s-maxage=20, x-no-store")], None),
            ([("Cache-Control", "max-age=0, public")], 0),
            ([("Cache-Control", "max-age=20, max-age=10")], 0),
            ([("Cache-Control", "max-age")], 0),
            ([("Cache-Control", "max-age=-1")], 0),
            ([("Cache-Control", "max-age=10.5")], 0),
            ([("Cache-Control", 'max-age="10')], 0),
            ([("Cache-Control", "max-age=20"), ("Age", "21")], 0),
            ([("Cache-Control", "max-age=20"), ("Age", "4, 20")], 16),
            ([("Cache-Control", "max-age=20"), ("Age", "-1")], 20),
            ([("Cache-Control", f"max-age={'9' * 5000}")], 2**31),
            ([("Cache-Control", f"max-age={'0' * 5000}1")], 1),
        ]
        for headers, expected in cases:
            with self.subTest(expected=expected, header=headers[0][1][:70]):
                self.assertEqual(
                    parse_cache_control_ttl(httpx.Headers(headers)), expected
                )
        self.assertEqual(parse_cache_control_ttl({"CACHE-CONTROL": "max-age=15"}), 15)


class SearchCacheTest(unittest.IsolatedAsyncioTestCase):
    async def test_search_cache_lifetimes(self):
        cases = [
            ({"Cache-Control": "public, no-store, max-age=600"}, 0),
            ({"Cache-Control": "max-age=0"}, 0),
            ({"Cache-Control": "no-cache, max-age=600"}, 0),
            ({"Cache-Control": "max-age=invalid"}, 0),
            ({"Cache-Control": "max-age=12", "Age": "12"}, 0),
            ({"Cache-Control": "max-age=12", "Age": "2"}, 10),
            ({}, 60),
        ]
        for headers, ttl in cases:
            for backend in ("memory", "disk"):
                for method in ("search", "asearch"):
                    with self.subTest(headers=headers, backend=backend, method=method):
                        await self._check_search_lifetime(headers, ttl, backend, method)

    async def _check_search_lifetime(self, headers, ttl, backend, method):
        response = httpx.Response(
            200,
            headers=headers,
            json={"query": {"pages": [{"pageid": 42, "imageinfo": [{}]}]}},
            request=httpx.Request("GET", "https://example.com"),
        )
        with tempfile.TemporaryDirectory() as directory:
            cache = (
                DiskCache(cache_dir=directory, default_ttl=60)
                if backend == "disk"
                else MemoryCache(default_ttl=60)
            )
            client = WikimediaClient(cache=cache)
            http_client = httpx.AsyncClient if method == "asearch" else httpx.Client

            async def search():
                if method == "asearch":
                    return await client.asearch("forest")
                return client.search("forest")

            with (
                patch.object(http_client, "get", return_value=response) as request,
                patch("stock_fetcher.cache.time.time", return_value=1000) as clock,
                patch.object(cache, "set", wraps=cache.set) as write,
            ):
                self.assertEqual((await search())[0].id, "42")
                if ttl:
                    clock.return_value = 1000 + ttl - 0.1
                    self.assertEqual((await search())[0].id, "42")
                    request.assert_called_once()
                    clock.return_value = 1000 + ttl
                self.assertEqual((await search())[0].id, "42")
                self.assertEqual(request.call_count, 2)
                self.assertEqual(write.call_count, 2 if ttl else 0)

    async def test_wikimedia_cache_uses_offset(self):
        def reply(*_args, params, **_kwargs):
            return httpx.Response(
                200,
                json={
                    "query": {
                        "pages": [
                            {"pageid": params["gsroffset"], "imageinfo": [{}]},
                        ]
                    }
                },
                request=httpx.Request("GET", "https://example.com"),
            )

        cache = MemoryCache()
        client = WikimediaClient(cache=cache)
        with (
            patch.object(httpx.Client, "get", side_effect=reply) as sync_request,
            patch.object(httpx.AsyncClient, "get", side_effect=reply) as async_request,
        ):
            first = client.search("forest", cursor=encode_cursor(page=2, offset=15))
            second = await client.asearch(
                "forest", cursor=encode_cursor(page=2, offset=30)
            )
            public = WikimediaClient(api_key="unused-by-wikimedia", cache=cache)
            equivalent = await public.asearch("forest", page=3)
        self.assertEqual(first[0].id, "15")
        self.assertEqual(second[0].id, "30")
        self.assertEqual(equivalent, second)
        sync_request.assert_called_once()
        async_request.assert_awaited_once()

    async def test_page_cache_reuses_empty_results_for_the_same_query(self):
        client = OpenverseClient(cache=MemoryCache())
        response = httpx.Response(
            200,
            json={"results": []},
            request=httpx.Request("GET", "https://example.com"),
        )
        with (
            patch.object(httpx.Client, "get", return_value=response) as sync_request,
            patch.object(
                httpx.AsyncClient, "get", return_value=response
            ) as async_request,
        ):
            self.assertEqual(client.search("Forest"), [])
            self.assertEqual(await client.asearch("  Forest "), [])
            self.assertEqual(await client.asearch("forest"), [])
            self.assertEqual(await client.asearch("Forest", page=2), [])
        sync_request.assert_called_once()
        self.assertEqual(async_request.await_count, 2)

    async def test_disk_cache_separates_credentials_and_ignores_legacy_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = DiskCache(cache_dir=directory)
            legacy_key = build_cache_key("openverse", "forest", 15)
            cache.set(legacy_key, [])

            first = OpenverseClient(api_key="synthetic-first-auth", cache=cache)
            second = OpenverseClient(api_key="synthetic-second-auth", cache=cache)
            anonymous = OpenverseClient(cache=cache)

            def reply(image_id):
                return httpx.Response(
                    200,
                    json={"results": [{"id": image_id}]},
                    request=httpx.Request("GET", "https://example.com"),
                )

            with (
                patch.object(
                    httpx.Client, "get", side_effect=[reply("first"), reply("public")]
                ) as sync_request,
                patch.object(
                    httpx.AsyncClient, "get", return_value=reply("second")
                ) as async_request,
            ):
                self.assertEqual(first.search("forest")[0].id, "first")
                self.assertEqual((await second.asearch("forest"))[0].id, "second")
                self.assertEqual(anonymous.search("forest")[0].id, "public")
                reopened = OpenverseClient(
                    api_key=first.api_key, cache=DiskCache(cache_dir=directory)
                )
                self.assertEqual((await reopened.asearch("forest"))[0].id, "first")
            self.assertEqual(sync_request.call_count, 2)
            async_request.assert_awaited_once()
            self.assertEqual(cache.get(legacy_key), [])
            entries = list(Path(directory).glob("*.json"))
            self.assertEqual(len(entries), 4)
            for entry in entries:
                content = entry.read_text(encoding="utf-8")
                self.assertNotIn(first.api_key, content)
                self.assertNotIn(second.api_key, content)

    async def test_in_flight_search_preserves_its_credential_scope(self):
        client = OpenverseClient(api_key="original", cache=MemoryCache())

        async def reply(http_client, *_args, **_kwargs):
            credential = http_client.headers["Authorization"].removeprefix("Bearer ")
            client.api_key = "rotated"
            return httpx.Response(
                200,
                json={"results": [{"id": credential}]},
                request=httpx.Request("GET", "https://example.com"),
            )

        with patch.object(
            httpx.AsyncClient, "get", autospec=True, side_effect=reply
        ) as request:
            self.assertEqual((await client.asearch("forest"))[0].id, "original")
            self.assertEqual((await client.asearch("forest"))[0].id, "rotated")
            client.api_key = "original"
            self.assertEqual((await client.asearch("forest"))[0].id, "original")
        self.assertEqual(request.await_count, 2)


if __name__ == "__main__":
    unittest.main()
