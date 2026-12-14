import unittest
from unittest.mock import patch

import httpx

from stock_fetcher import (
    APIConnectionError,
    AuthenticationError,
    ClientFactory,
    MemoryCache,
    PexelsClient,
    PexelsWebClient,
    ProviderSearchStatus,
    WebSearchBlockedError,
)
from stock_fetcher.rate_limit import AdaptiveRateLimiter

PHOTOS = """<main>
  <a href="https://outside.example/photo/external-88/"><img src="https://images.pexels.com/photos/88/p.jpg"></a>
  <a href="/photo/bad-88/"><img src="https://images.pexels.com.evil.example/photos/88/p.jpg"></a>
  <a href="https://[malformed"><img src="https://images.pexels.com/photos/88/p.jpg"></a>
  <a href="/photo/first-12/?ref=search#photo" aria-label="First photo">
    <picture><source data-srcset="//images.pexels.com/photos/12/large.jpg 800w,
                                  //images.pexels.com/photos/12/small.jpg 200w,
                                  https://images.pexels.com/photos/99/p.jpg 1200w">
    <img src="data:image/png;base64,placeholder"></picture></a>
  <a href="/photo/duplicate-12/"><img src="https://images.pexels.com/photos/12/dup.jpg"></a>
  <a href="/photo/second-34/"><img data-src="https://images.pexels.com/photos/34/p.jpg" alt="Second photo"></a>
  <a href="/video/clip-17/"><video src="https://videos.pexels.com/video-files/17/clip.mp4"></video></a>
</main>"""

VIDEOS = """<main>
  <a href="/video/first-17/" aria-label="First clip">
    <video poster="https://images.pexels.com/videos/17/poster.jpg">
      <source src="https://outside.example/preview.mp4">
      <source data-src="//videos.pexels.com/video-files/17/preview.mp4">
    </video>
  </a>
  <a href="/video/preview-only-28/"><img src="https://images.pexels.com/videos/28/poster.jpg"></a>
  <a href="/video/duplicate-28/"><video src="https://videos.pexels.com/video-files/28/preview.mp4"></video></a>
  <a href="/video/page-only-39/">Open video</a>
  <a href="/photo/photo-91/"><img src="https://images.pexels.com/photos/91/p.jpg"></a>
</main>"""

ALLOW_ROBOTS = "User-agent: *\nAllow: /search/\n"
DENY_ROBOTS = "User-agent: *\nDisallow: /search/\n"


def html_response(html, **headers):
    return httpx.Response(
        200, text=html, headers={"Content-Type": "text/html", **headers}
    )


class PexelsWebParserTest(unittest.TestCase):
    def test_photo_cards_filter_invalid_links_and_choose_largest_matching_rendition(
        self,
    ):
        photos = PexelsWebClient.parse_images(PHOTOS)
        self.assertEqual([photo.id for photo in photos], ["12", "34"])
        self.assertEqual(photos[0].url_page, "https://www.pexels.com/photo/first-12/")
        self.assertEqual(
            photos[0].url_original, "https://images.pexels.com/photos/12/large.jpg"
        )
        self.assertEqual(photos[0].title, "First photo")
        self.assertEqual(photos[1].title, "Second photo")
        self.assertEqual(len(PexelsWebClient.parse_images(PHOTOS, limit=0)), 1)

    def test_video_cards_are_deduplicated_and_keep_optional_media(self):
        videos = PexelsWebClient.parse_videos(VIDEOS)
        self.assertEqual([video.id for video in videos], ["17", "28", "39"])
        self.assertEqual(
            videos[0].url_video, "https://videos.pexels.com/video-files/17/preview.mp4"
        )
        self.assertEqual(
            videos[0].url_thumb, "https://images.pexels.com/videos/17/poster.jpg"
        )
        self.assertEqual(videos[0].title, "First clip")
        self.assertTrue(videos[1].url_video.endswith("/28/preview.mp4"))
        self.assertTrue(videos[1].url_thumb.endswith("/28/poster.jpg"))
        self.assertIsNone(videos[2].url_video)
        self.assertEqual(len(PexelsWebClient.parse_videos(VIDEOS, limit=2)), 2)

    def test_recognized_empty_search_is_distinct_from_challenge_or_unknown_layout(self):
        for parser in (PexelsWebClient.parse_images, PexelsWebClient.parse_videos):
            self.assertEqual(parser("<main><h1>No results found</h1></main>"), [])
            for html in (
                "<title>Just a moment...</title>",
                "<main><img src='logo.svg'></main>",
            ):
                with (
                    self.subTest(html=html),
                    self.assertRaisesRegex(APIConnectionError, "No recognizable"),
                ):
                    parser(html)


class PexelsWebTransportTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = PexelsWebClient(
            cache=MemoryCache(), rate_limiter=AdaptiveRateLimiter(max_retries=0)
        )
        self.requests = []

    def transport(self, search_response, robots=ALLOW_ROBOTS):
        def handle(request):
            self.requests.append(request)
            if request.url.path == "/robots.txt":
                return httpx.Response(200, text=robots)
            return search_response(request)

        return httpx.MockTransport(handle)

    async def test_photo_fallback_uses_encoded_query_and_reuses_cache_in_async(self):
        http = httpx.Client(transport=self.transport(lambda _: html_response(PHOTOS)))
        with (
            patch.dict("os.environ", {"PEXELS_API_KEY": ""}),
            patch("stock_fetcher.clients.pexels_web.httpx.Client", return_value=http),
            patch(
                "stock_fetcher.clients.pexels_web.httpx.AsyncClient",
                side_effect=AssertionError("cache miss"),
            ),
        ):
            client = ClientFactory.get("pexels", cache=MemoryCache())
            images = client.search("café & flowers", limit=1, cursor="p2")
            self.assertEqual(
                await client.asearch("café & flowers", limit=1, page=2), images
            )
        self.assertEqual([image.id for image in images], ["12"])
        request = self.requests[1]
        self.assertEqual(
            request.url.raw_path, b"/search/caf%C3%A9%20%26%20flowers/?page=2"
        )
        self.assertEqual(dict(request.url.params), {"page": "2"})
        self.assertNotIn("Authorization", request.headers)

    async def test_video_queries_use_video_search_in_both_paths(self):
        video_transport = self.transport(lambda _: html_response(VIDEOS))
        sync = httpx.Client(transport=video_transport)
        async_client = httpx.AsyncClient(transport=video_transport)
        with (
            patch("stock_fetcher.clients.pexels_web.httpx.Client", return_value=sync),
            patch(
                "stock_fetcher.clients.pexels_web.httpx.AsyncClient",
                return_value=async_client,
            ),
        ):
            videos = self.client.search_videos("example video", limit=1)
            self.assertEqual(
                await self.client.asearch_videos("example video", limit=1), videos
            )
        self.assertEqual([video.id for video in videos], ["17"])
        for request in self.requests[1::2]:
            self.assertEqual(request.url.raw_path, b"/search/videos/example%20video/")
            self.assertEqual(dict(request.url.params), {})

    async def test_async_bulk_search_follows_an_allowed_same_origin_redirect(self):
        def respond(request):
            if request.url.path == "/search/forest/":
                return httpx.Response(
                    302, headers={"Location": "/search/forest-trees/"}
                )
            return html_response(PHOTOS)

        http = httpx.AsyncClient(transport=self.transport(respond))
        with (
            patch.dict("os.environ", {"PEXELS_API_KEY": ""}),
            patch(
                "stock_fetcher.clients.pexels_web.httpx.AsyncClient", return_value=http
            ),
        ):
            results = await ClientFactory.asearch_all(
                "forest", providers=["pexels"], limit=1
            )
        self.assertEqual([image.id for image in results["pexels"]], ["12"])
        self.assertEqual(
            [request.url.path for request in self.requests],
            ["/robots.txt", "/search/forest/", "/search/forest-trees/"],
        )

    async def test_robots_wildcard_prevents_both_photo_and_video_search_requests(self):
        def unexpected(_):
            self.fail("a disallowed search reached the transport")

        transport = self.transport(unexpected, robots=DENY_ROBOTS)
        sync = httpx.Client(transport=transport)
        async_client = httpx.AsyncClient(transport=transport)
        with (
            patch("stock_fetcher.clients.pexels_web.httpx.Client", return_value=sync),
            patch(
                "stock_fetcher.clients.pexels_web.httpx.AsyncClient",
                return_value=async_client,
            ),
        ):
            with self.assertRaisesRegex(APIConnectionError, "robots.txt disallows"):
                self.client.search("example image")
            with self.assertRaisesRegex(APIConnectionError, "robots.txt disallows"):
                await self.client.asearch_videos("example video")
        self.assertEqual(
            [request.url.path for request in self.requests], ["/robots.txt"] * 2
        )

    async def test_bulk_search_distinguishes_blocked_pexels_from_missing_api_keys(self):
        from stock_fetcher.provider import ProviderAuth, ProviderClient, SearchPage

        class RequiredKeyProvider(ProviderClient):
            name = "key-only-test"
            auth = ProviderAuth.REQUIRED
            api_key_env = "KEY_ONLY_TEST_API_KEY"
            access_mode = "REST API"

            def fetch_page(self, query):
                return SearchPage([])

            async def afetch_page(self, query):
                return SearchPage([])

        def unexpected(_):
            self.fail("only the Pexels robots.txt request should reach transport")

        http = httpx.AsyncClient(
            transport=self.transport(unexpected, robots=DENY_ROBOTS)
        )
        with (
            patch.object(
                ClientFactory,
                "_clients",
                {**ClientFactory._clients, "key-only-test": RequiredKeyProvider},
            ),
            patch.dict(
                "os.environ",
                {"PEXELS_API_KEY": "", "KEY_ONLY_TEST_API_KEY": ""},
            ),
            patch(
                "stock_fetcher.clients.pexels_web.httpx.AsyncClient", return_value=http
            ),
        ):
            outcomes = await ClientFactory.asearch_all_detailed(
                "forest", providers=["pexels", "key-only-test"]
            )
        self.assertEqual(
            outcomes["pexels"].status, ProviderSearchStatus.WEB_SEARCH_BLOCKED
        )
        self.assertEqual(
            outcomes["key-only-test"].status, ProviderSearchStatus.MISSING_CREDENTIALS
        )
        self.assertEqual(
            [request.url.path for request in self.requests], ["/robots.txt"]
        )

    async def test_redirects_are_rechecked_before_following(self):
        for target, error in (
            ("https://outside.example/search/", "redirected outside"),
            ("/search/private/", "robots.txt disallows"),
        ):
            with self.subTest(target=target):
                transport = self.transport(
                    lambda _: httpx.Response(302, headers={"Location": target}),
                    robots=ALLOW_ROBOTS + "Disallow: /search/private/\n",
                )
                async_client = httpx.AsyncClient(transport=transport)
                self.requests.clear()
                with (
                    patch(
                        "stock_fetcher.clients.pexels_web.httpx.AsyncClient",
                        return_value=async_client,
                    ),
                    self.assertRaisesRegex(APIConnectionError, error),
                ):
                    await self.client.asearch("example image")
                self.assertEqual(
                    [request.url.path for request in self.requests],
                    ["/robots.txt", "/search/example image/"],
                )

    def test_robots_page_21_and_cloudflare_challenge_raise_web_search_blocked(self):
        page_robots = "User-agent: *\nDisallow: *page=21\n"
        transport = self.transport(
            lambda _: self.fail("page 21 should be blocked by robots.txt"),
            robots=page_robots,
        )
        with (
            patch(
                "stock_fetcher.clients.pexels_web.httpx.Client",
                return_value=httpx.Client(transport=transport),
            ),
            self.assertRaisesRegex(WebSearchBlockedError, "robots.txt disallows"),
        ):
            self.client.search("aurora", page=21)

        challenge = httpx.Response(
            403,
            text="<title>Just a moment...</title>",
            headers={"Content-Type": "text/html", "cf-mitigated": "challenge"},
        )
        with (
            patch(
                "stock_fetcher.clients.pexels_web.httpx.Client",
                return_value=httpx.Client(
                    transport=self.transport(lambda _: challenge)
                ),
            ),
            self.assertRaisesRegex(WebSearchBlockedError, "anti-bot challenge"),
        ):
            self.client.search("aurora")

    def test_web_http_failures_and_no_store_responses_are_never_cached(self):
        responses = iter(
            (
                httpx.Response(403),
                httpx.Response(200, json={"not": "html"}),
                html_response(PHOTOS, **{"Cache-Control": "no-store"}),
                html_response(PHOTOS),
            )
        )
        transport = self.transport(lambda _: next(responses))
        for error in ("403", "did not return HTML"):
            with (
                patch(
                    "stock_fetcher.clients.pexels_web.httpx.Client",
                    return_value=httpx.Client(transport=transport),
                ),
                self.assertRaisesRegex(APIConnectionError, error),
            ):
                self.client.search("example image")
        for _ in range(2):
            with patch(
                "stock_fetcher.clients.pexels_web.httpx.Client",
                return_value=httpx.Client(transport=transport),
            ):
                self.assertEqual(self.client.search("example image")[0].id, "12")
        self.assertEqual(self.client.search("example image")[0].id, "12")
        self.assertEqual(len(self.requests), 8)

    def test_invalid_robots_response_does_not_trigger_search(self):
        def block(request):
            self.requests.append(request)
            return html_response("<title>Just a moment...</title>")

        http = httpx.Client(transport=httpx.MockTransport(block))
        with (
            patch("stock_fetcher.clients.pexels_web.httpx.Client", return_value=http),
            self.assertRaisesRegex(
                APIConnectionError, "robots.txt did not return plain text"
            ),
        ):
            self.client.search("example image")
        self.assertEqual(
            [request.url.path for request in self.requests], ["/robots.txt"]
        )

    async def test_explicit_and_env_api_keys_use_only_the_api_even_when_rejected(self):
        def reject(request):
            self.requests.append(request)
            return httpx.Response(403)

        transport = httpx.MockTransport(reject)
        sync = httpx.Client(transport=transport)
        async_client = httpx.AsyncClient(transport=transport)
        with (
            patch.dict("os.environ", {"PEXELS_API_KEY": "env-key"}),
            patch("stock_fetcher.clients.pexels.httpx.Client", return_value=sync),
            patch(
                "stock_fetcher.clients.pexels.httpx.AsyncClient",
                return_value=async_client,
            ),
        ):
            with self.assertRaises(AuthenticationError):
                PexelsClient(api_key="explicit-key").search("forest")
            with self.assertRaises(AuthenticationError):
                await PexelsClient().asearch("forest")
        self.assertEqual(
            [request.url.host for request in self.requests], ["api.pexels.com"] * 2
        )
        self.assertEqual(
            [request.headers["Authorization"] for request in self.requests],
            ["explicit-key", "env-key"],
        )
