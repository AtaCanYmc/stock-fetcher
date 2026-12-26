import asyncio
import os
import sys
import time
import unittest
from base64 import urlsafe_b64encode
from unittest.mock import MagicMock, patch

import httpx

# Ensure local src directory takes precedence
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))

from stock_fetcher import ClientFactory
from stock_fetcher.cache import MemoryCache, build_cache_key
from stock_fetcher.clients.pexels import PexelsClient
from stock_fetcher.clients.wikimedia import WikimediaClient
from stock_fetcher.exceptions import RateLimitExceededError
from stock_fetcher.models import StockImage
from stock_fetcher.pagination import (
    build_next_cursor,
    build_prev_cursor,
    decode_cursor,
    encode_cursor,
    normalize_pagination,
)
from stock_fetcher.rate_limit import (
    AdaptiveRateLimiter,
    parse_rate_limit_headers,
)


class PaginationTest(unittest.TestCase):
    """Test deterministic pagination cursor normalization and encoding."""

    def test_cursor_roundtrip_encoding(self):
        cursor = encode_cursor(page=3, offset=30)
        self.assertIsInstance(cursor, str)
        page, offset = decode_cursor(cursor)
        self.assertEqual(page, 3)
        self.assertEqual(offset, 30)

    def test_decode_fallback_formats(self):
        # Plain digit string
        self.assertEqual(decode_cursor("5"), (5, 0))
        # "p" prefix
        self.assertEqual(decode_cursor("p4"), (4, 0))
        # None or invalid base64
        self.assertEqual(decode_cursor(None), (1, 0))
        self.assertEqual(decode_cursor(""), (1, 0))
        self.assertEqual(decode_cursor("%%%invalid-b64%%%"), (1, 0))

    def test_malformed_cursor_positions_fall_back_to_first_page(self):
        invalid_payloads = (
            b'{"page":null,"offset":5}',
            b'{"page":2,"offset":[]}',
            b'{"page":2,"offset":1e400}',
            b'{"page":2,"offset":NaN}',
        )
        invalid_cursors = [
            urlsafe_b64encode(payload).decode() for payload in invalid_payloads
        ]
        invalid_cursors.extend(("p²", "²", "1" * 1025, encode_cursor(2, 10) + "!"))
        for cursor in invalid_cursors:
            with self.subTest(cursor=cursor[:40]):
                self.assertEqual(
                    normalize_pagination(5, page=8, cursor=cursor), (5, 1, 0)
                )

    def test_nonfinite_inputs_and_fallback_limit_respect_bounds(self):
        self.assertEqual(normalize_pagination(float("inf"), max_limit=3), (3, 1, 0))
        self.assertEqual(normalize_pagination(None, page=float("inf")), (15, 1, 0))
        self.assertEqual(
            normalize_pagination(0, page=2, offset=float("inf")), (1, 2, 1)
        )

    def test_normalize_pagination_variations(self):
        # 1. Default first page
        limit, page, offset = normalize_pagination(limit=10)
        self.assertEqual((limit, page, offset), (10, 1, 0))

        # 2. Page specified
        limit, page, offset = normalize_pagination(limit=15, page=4)
        self.assertEqual((limit, page, offset), (15, 4, 45))

        # 3. Direct offset specified
        limit, page, offset = normalize_pagination(limit=20, offset=60)
        self.assertEqual((limit, page, offset), (20, 4, 60))

        # 4. Cursor specified
        c = encode_cursor(page=5, offset=100)
        limit, page, offset = normalize_pagination(limit=25, cursor=c)
        self.assertEqual((limit, page, offset), (25, 5, 100))

    def test_build_next_and_prev_cursors(self):
        # If returned fewer than limit -> has_more is False -> next_cursor is None
        self.assertIsNone(
            build_next_cursor(page=1, limit=10, returned_count=8, offset=0)
        )

        # Full page returned -> next cursor computed
        next_c = build_next_cursor(page=1, limit=10, returned_count=10, offset=0)
        self.assertIsNotNone(next_c)
        p, off = decode_cursor(next_c)
        self.assertEqual(p, 2)
        self.assertEqual(off, 10)

        # Prev cursor on page 1 is None
        self.assertIsNone(build_prev_cursor(page=1, limit=10, offset=0))

        # Prev cursor on page 3 points to page 2
        prev_c = build_prev_cursor(page=3, limit=10, offset=20)
        self.assertIsNotNone(prev_c)
        p, off = decode_cursor(prev_c)
        self.assertEqual(p, 2)
        self.assertEqual(off, 10)

    def test_cache_key_isolation_by_page(self):
        key_p1 = build_cache_key("pexels", "aurora", 10, page=1)
        key_p2 = build_cache_key("pexels", "aurora", 10, page=2)
        self.assertEqual(key_p1, "pexels:aurora:10")
        self.assertEqual(key_p2, "pexels:aurora:10:p2")
        self.assertNotEqual(key_p1, key_p2)

    def test_paginated_result_wrapper(self):
        client = PexelsClient(api_key="test_key")
        sample_img = StockImage(
            id="1",
            source="pexels",
            url_page="https://pexels.com/1",
            url_original="https://images.pexels.com/1.jpg",
        )

        with patch.object(client, "search", return_value=[sample_img] * 10):
            res = client.search_paginated("forest", limit=10, page=2)
            self.assertEqual(len(res.items), 10)
            self.assertEqual(res.pagination.page, 2)
            self.assertEqual(res.pagination.offset, 10)
            self.assertTrue(res.pagination.has_more)
            self.assertIsNotNone(res.pagination.next_cursor)
            self.assertIsNotNone(res.pagination.prev_cursor)

    def test_wikimedia_offset_mapping(self):
        client = WikimediaClient()
        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        mock_resp.headers = {}
        mock_resp.json.return_value = {
            "query": {
                "pages": [
                    {
                        "pageid": 101,
                        "title": "File:Glacier.jpg",
                        "imageinfo": [
                            {"url": "http://img", "thumburl": "http://thumb"}
                        ],
                    }
                ]
            }
        }

        with patch("httpx.Client.request", return_value=mock_resp) as mock_req:
            client.search("glacier", limit=15, page=3)
            # offset for page 3 with limit 15 should be (3 - 1) * 15 = 30
            self.assertTrue(mock_req.called)
            called_params = mock_req.call_args[1].get("params", {})
            self.assertEqual(called_params.get("gsroffset"), 30)
            self.assertEqual(called_params.get("gsrlimit"), 15)


class ProviderPaginationTest(unittest.IsolatedAsyncioTestCase):
    async def test_provider_caps_and_cursor_position_match_sync_and_async_requests(
        self,
    ):
        cases = (
            ("pexels", 80, "per_page", "page", 3),
            ("pixabay", 100, "per_page", "page", 3),
            ("unsplash", 30, "per_page", "page", 3),
            ("flickr", 50, None, "page", 3),
            ("openverse", 100, "page_size", "page", 3),
            ("wikimedia", 100, "gsrlimit", "gsroffset", 200),
        )
        response = httpx.Response(
            200, json={}, request=httpx.Request("GET", "https://example.com")
        )
        for provider, cap, limit_param, position_param, position in cases:
            with self.subTest(provider=provider):
                client = ClientFactory.get(provider, api_key="test_key")
                client.rate_limiter = AdaptiveRateLimiter()
                image = StockImage(
                    id="1", source=provider, url_page="", url_original=""
                )
                # A legacy page-only cursor must override the explicit page.
                with (
                    patch.object(
                        client,
                        "_parse_html" if provider == "flickr" else "_parse_payload",
                        return_value=[image] * cap,
                    ) as parse,
                    patch.object(
                        httpx.Client, "get", return_value=response
                    ) as sync_get,
                    patch.object(
                        httpx.AsyncClient, "get", return_value=response
                    ) as async_get,
                ):
                    sync_result = client.search_paginated(
                        "forest", limit=150, page=9, cursor="p3"
                    )
                    async_result = await client.asearch_paginated(
                        "forest", limit=150, page=9, cursor="3"
                    )
                self.assertEqual(sync_result, async_result)
                metadata = sync_result.pagination
                self.assertEqual(
                    (metadata.limit, metadata.page, metadata.offset), (cap, 3, cap * 2)
                )
                self.assertEqual(metadata.count, cap)
                self.assertTrue(metadata.has_more)
                self.assertEqual(decode_cursor(metadata.next_cursor), (4, cap * 3))
                self.assertEqual(decode_cursor(metadata.prev_cursor), (2, cap))
                for get in (sync_get, async_get):
                    params = get.call_args.kwargs["params"]
                    self.assertEqual(params[position_param], position)
                    if limit_param:
                        self.assertEqual(params[limit_param], cap)
                if provider == "flickr":
                    self.assertEqual(
                        [args.args[1] for args in parse.call_args_list], [cap, cap]
                    )

    async def test_page_provider_recalculates_opaque_offset_and_stops_after_short_page(
        self,
    ):
        client = ClientFactory.get("unsplash", api_key="test_key", cache=MemoryCache())
        client.rate_limiter = AdaptiveRateLimiter()
        image = StockImage(id="1", source="unsplash", url_page="", url_original="")
        response = httpx.Response(
            200, json={}, request=httpx.Request("GET", "https://example.com")
        )
        with (
            patch.object(client, "_parse_payload", side_effect=[[image] * 31, []]),
            patch.object(httpx.Client, "get", return_value=response) as sync_get,
            patch.object(httpx.AsyncClient, "get", return_value=response) as async_get,
        ):
            # Offsets encoded with a prior limit cannot override a page-only request.
            cursor = encode_cursor(page=2, offset=80)
            first = client.search_paginated("forest", limit=80, cursor=cursor)
            cached = await client.asearch_paginated("forest", limit=30, page=2)
            final = await client.asearch_paginated(
                "forest", limit=80, cursor=first.pagination.next_cursor
            )
        self.assertEqual(first, cached)
        self.assertEqual(
            (first.pagination.limit, first.pagination.offset, first.pagination.count),
            (30, 30, 31),
        )
        self.assertEqual(decode_cursor(first.pagination.next_cursor), (3, 60))
        self.assertEqual(
            (final.pagination.page, final.pagination.offset, final.pagination.count),
            (3, 60, 0),
        )
        self.assertFalse(final.pagination.has_more)
        self.assertIsNone(final.pagination.next_cursor)
        self.assertEqual(decode_cursor(final.pagination.prev_cursor), (2, 30))
        sync_get.assert_called_once()
        async_get.assert_awaited_once()
        self.assertEqual(sync_get.call_args.kwargs["params"]["page"], 2)
        self.assertEqual(async_get.call_args.kwargs["params"]["page"], 3)

    async def test_wikimedia_preserves_unaligned_offset_and_previous_cursor(self):
        client = WikimediaClient()
        client.rate_limiter = AdaptiveRateLimiter()
        image = StockImage(id="1", source="wikimedia", url_page="", url_original="")
        response = httpx.Response(
            200, json={}, request=httpx.Request("GET", "https://example.com")
        )
        with (
            patch.object(
                client,
                "_parse_payload",
                side_effect=[[image] * 5, [image], [image], []],
            ),
            patch.object(httpx.Client, "get", return_value=response) as sync_get,
            patch.object(httpx.AsyncClient, "get", return_value=response) as async_get,
        ):
            first = client.search_paginated(
                "forest", limit=5, cursor=encode_cursor(page=7, offset=3)
            )
            following = await client.asearch_paginated(
                "forest", limit=5, cursor=first.pagination.next_cursor
            )
            previous = await client.asearch_paginated(
                "forest", limit=5, cursor=first.pagination.prev_cursor
            )
            resized = await client.asearch_paginated(
                "forest", limit=2, cursor=first.pagination.next_cursor
            )
        self.assertEqual((first.pagination.page, first.pagination.offset), (1, 3))
        self.assertEqual(decode_cursor(first.pagination.next_cursor), (2, 8))
        self.assertEqual(decode_cursor(first.pagination.prev_cursor), (1, 0))
        self.assertEqual(
            (following.pagination.page, following.pagination.offset), (2, 8)
        )
        self.assertFalse(following.pagination.has_more)
        self.assertIsNone(following.pagination.next_cursor)
        self.assertEqual(decode_cursor(following.pagination.prev_cursor), (1, 3))
        self.assertEqual((previous.pagination.page, previous.pagination.offset), (1, 0))
        self.assertIsNone(previous.pagination.prev_cursor)
        self.assertEqual((resized.pagination.page, resized.pagination.offset), (5, 8))
        self.assertEqual(sync_get.call_args.kwargs["params"]["gsroffset"], 3)
        self.assertEqual(
            [args.kwargs["params"]["gsroffset"] for args in async_get.await_args_list],
            [8, 0, 8],
        )


class RateLimiterTest(unittest.TestCase):
    """Test rate limit header parsing, adaptive pacing, and exponential backoff."""

    def test_parse_rate_limit_headers(self):
        # 1. Pexels / standard format
        headers = {
            "X-Ratelimit-Limit": "200",
            "X-Ratelimit-Remaining": "42",
            "X-Ratelimit-Reset": "15",
        }
        info = parse_rate_limit_headers(headers)
        self.assertEqual(info.limit, 200)
        self.assertEqual(info.remaining, 42)
        self.assertEqual(info.reset_seconds, 15.0)

        # 2. Retry-After format (429 response)
        headers_429 = {
            "Retry-After": "45",
            "X-RateLimit-Remaining": "0",
        }
        info_429 = parse_rate_limit_headers(headers_429)
        self.assertEqual(info_429.reset_seconds, 45.0)
        self.assertEqual(info_429.remaining, 0)

        # 3. Epoch timestamp in reset header (> 1e9)
        future_ts = time.time() + 60.0
        headers_epoch = {"x-ratelimit-reset": str(future_ts)}
        info_epoch = parse_rate_limit_headers(headers_epoch)
        self.assertAlmostEqual(info_epoch.reset_seconds, 60.0, delta=2.0)

    def test_adaptive_pacing_when_quota_low(self):
        limiter = AdaptiveRateLimiter()
        # Initial pacing is 0
        self.assertEqual(limiter.get_pacing_delay("pexels"), 0.0)

        # Record a response with remaining = 1
        resp = MagicMock(spec=httpx.Response)
        resp.headers = {
            "x-ratelimit-remaining": "1",
            "x-ratelimit-reset": "0.8",
        }
        limiter.record_response("pexels", resp)

        # Pacing should now be activated
        pacing = limiter.get_pacing_delay("pexels")
        self.assertGreater(pacing, 0.0)
        self.assertLessEqual(pacing, 1.0)

    def test_exponential_backoff_retry_success(self):
        limiter = AdaptiveRateLimiter(base_delay=0.01, max_delay=0.1, max_retries=3)

        call_count = 0

        def flaky_request():
            nonlocal call_count
            call_count += 1
            resp = MagicMock(spec=httpx.Response)
            if call_count < 3:
                resp.status_code = 429
                resp.headers = {"Retry-After": "0.01"}
                return resp
            resp.status_code = 200
            resp.headers = {"X-Ratelimit-Remaining": "100"}
            return resp

        final_resp = limiter.execute_sync(flaky_request, provider="test_prov")
        self.assertEqual(final_resp.status_code, 200)
        self.assertEqual(call_count, 3)

    def test_rate_limit_exceeded_error_on_exhaustion(self):
        limiter = AdaptiveRateLimiter(base_delay=0.01, max_delay=0.05, max_retries=2)

        def throttled_request():
            resp = MagicMock(spec=httpx.Response)
            resp.status_code = 429
            resp.headers = {"Retry-After": "10"}
            return resp

        with self.assertRaises(RateLimitExceededError) as ctx:
            limiter.execute_sync(throttled_request, provider="pexels")

        self.assertIn("Exhausted 2 retries", str(ctx.exception))
        self.assertEqual(ctx.exception.retry_after, 10.0)
        self.assertEqual(ctx.exception.provider, "pexels")

    def test_async_exponential_backoff_retry(self):
        limiter = AdaptiveRateLimiter(base_delay=0.01, max_delay=0.05, max_retries=2)
        call_count = 0

        async def aflaky_request():
            nonlocal call_count
            call_count += 1
            resp = MagicMock(spec=httpx.Response)
            if call_count == 1:
                resp.status_code = 429
                resp.headers = {"Retry-After": "0.01"}
                return resp
            resp.status_code = 200
            resp.headers = {"X-Ratelimit-Remaining": "50"}
            return resp

        loop = asyncio.new_event_loop()
        try:
            res = loop.run_until_complete(
                limiter.execute_async(aflaky_request, provider="unsplash")
            )
            self.assertEqual(res.status_code, 200)
            self.assertEqual(call_count, 2)
        finally:
            loop.close()

    def test_retry_after_http_date_and_seconds_parsing(self):
        from email.utils import formatdate

        now = 1_700_000_000.0
        future_date = formatdate(now + 120.0, usegmt=True)
        past_date = formatdate(now - 30.0, usegmt=True)

        info_future = parse_rate_limit_headers({"Retry-After": future_date}, now=now)
        self.assertAlmostEqual(info_future.reset_seconds, 120.0, delta=1.0)
        self.assertEqual(info_future.recorded_at, now)

        info_past = parse_rate_limit_headers({"Retry-After": past_date}, now=now)
        self.assertEqual(info_past.reset_seconds, 0.0)

        info_invalid = parse_rate_limit_headers({"Retry-After": "not-a-date"}, now=now)
        self.assertIsNone(info_invalid.reset_seconds)

        info_capped = parse_rate_limit_headers({"Retry-After": "999999"}, now=now)
        self.assertEqual(info_capped.reset_seconds, 86400.0)

    def test_credential_scoped_quota_isolation_and_elapsed_time_pacing(self):
        limiter = AdaptiveRateLimiter()
        t0 = 1_700_000_000.0

        low_resp = MagicMock(spec=httpx.Response)
        low_resp.headers = {
            "X-RateLimit-Remaining": "1",
            "X-RateLimit-Reset": "2.0",
        }
        high_resp = MagicMock(spec=httpx.Response)
        high_resp.headers = {
            "X-RateLimit-Remaining": "100",
            "X-RateLimit-Reset": "60",
        }

        limiter.record_response("pexels", low_resp, credential="secret-key-a", now=t0)
        limiter.record_response("pexels", high_resp, credential="secret-key-b", now=t0)

        # Raw credentials must never appear in internal scope keys
        for key in limiter._provider_limits:
            self.assertNotIn("secret-key-a", key)
            self.assertNotIn("secret-key-b", key)

        # Separate limiter instances derive distinct keyed scope hashes
        other_limiter = AdaptiveRateLimiter()
        self.assertNotEqual(
            limiter._scope_key("pexels", "secret-key-a"),
            other_limiter._scope_key("pexels", "secret-key-a"),
        )
        self.assertEqual(
            limiter._scope_key("pexels", "secret-key-a"),
            limiter._scope_key("pexels", "secret-key-a"),
        )

        # Credential A is paced; Credential B is unaffected
        self.assertEqual(
            limiter.get_pacing_delay("pexels", credential="secret-key-b", now=t0), 0.0
        )
        self.assertEqual(
            limiter.get_pacing_delay("pexels", credential="secret-key-a", now=t0), 1.0
        )
        # After 1.5s elapsed, remaining reset is 0.5s
        self.assertAlmostEqual(
            limiter.get_pacing_delay("pexels", credential="secret-key-a", now=t0 + 1.5),
            0.5,
            delta=1e-6,
        )
        # After 2.5s elapsed, window has reset -> no pacing
        self.assertEqual(
            limiter.get_pacing_delay("pexels", credential="secret-key-a", now=t0 + 2.5),
            0.0,
        )

        # Without reset_seconds, burst pause decays with elapsed time
        no_reset_resp = MagicMock(spec=httpx.Response)
        no_reset_resp.headers = {"X-RateLimit-Remaining": "0"}
        limiter.record_response(
            "unsplash", no_reset_resp, credential="secret-key-c", now=t0
        )
        self.assertAlmostEqual(
            limiter.get_pacing_delay("unsplash", credential="secret-key-c", now=t0),
            0.5,
            delta=1e-6,
        )
        self.assertEqual(
            limiter.get_pacing_delay(
                "unsplash", credential="secret-key-c", now=t0 + 0.6
            ),
            0.0,
        )

    def test_sync_and_async_retry_after_http_date_and_error_masking(self):
        from email.utils import formatdate
        from unittest.mock import patch

        from stock_fetcher.base import mask_credentials

        limiter = AdaptiveRateLimiter(base_delay=0.01, max_delay=5.0, max_retries=1)
        future_date = formatdate(time.time() + 2.0, usegmt=True)

        # Sync with HTTP-date Retry-After
        sync_sleeps = []
        sync_calls = 0

        def sync_fetch():
            nonlocal sync_calls
            sync_calls += 1
            resp = MagicMock(spec=httpx.Response)
            if sync_calls == 1:
                resp.status_code = 429
                resp.headers = {"Retry-After": future_date}
                return resp
            resp.status_code = 200
            resp.headers = {"X-RateLimit-Remaining": "10"}
            return resp

        with patch(
            "stock_fetcher.rate_limit.time.sleep", side_effect=sync_sleeps.append
        ):
            res = limiter.execute_sync(
                sync_fetch, provider="pexels", credential="key-sync"
            )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(sync_sleeps), 1)
        self.assertGreater(sync_sleeps[0], 0.0)
        self.assertLessEqual(sync_sleeps[0], 5.0)

        # Async with HTTP-date Retry-After
        async_sleeps = []
        async_calls = 0

        async def async_fetch():
            nonlocal async_calls
            async_calls += 1
            resp = MagicMock(spec=httpx.Response)
            if async_calls == 1:
                resp.status_code = 429
                resp.headers = {"Retry-After": future_date}
                return resp
            resp.status_code = 200
            resp.headers = {"X-RateLimit-Remaining": "10"}
            return resp

        async def fake_asleep(delay):
            async_sleeps.append(delay)

        loop = asyncio.new_event_loop()
        try:
            with patch(
                "stock_fetcher.rate_limit.asyncio.sleep", side_effect=fake_asleep
            ):
                ares = loop.run_until_complete(
                    limiter.execute_async(
                        async_fetch, provider="pexels", credential="key-async"
                    )
                )
        finally:
            loop.close()
        self.assertEqual(ares.status_code, 200)
        self.assertEqual(len(async_sleeps), 1)
        self.assertGreater(async_sleeps[0], 0.0)

        # Shared error-masking helper masks raw keys, query params, and Bearer tokens
        masked = mask_credentials(
            Exception(
                "GET https://api.example.com?key=abc123&api_key=my_secret Bearer tok_999"
            ),
            api_key="my_secret",
        )
        self.assertNotIn("my_secret", masked)
        self.assertNotIn("abc123", masked)
        self.assertNotIn("tok_999", masked)


if __name__ == "__main__":
    unittest.main()
