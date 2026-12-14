import unittest
from unittest.mock import patch

import httpx

from stock_fetcher import (
    APIConnectionError,
    AuthenticationError,
    ClientFactory,
    MemoryCache,
    PixabayClient,
    PixabayWebClient,
    ProviderSearchStatus,
    WebSearchBlockedError,
)
from stock_fetcher.rate_limit import AdaptiveRateLimiter

PIXABAY_HTML = """<main>
  <a href="https://istockphoto.com/photo/sponsored-999"><img src="https://cdn.pixabay.com/photo/999.jpg"></a>
  <a href="/photos/bad-host-88/"><img src="https://cdn.pixabay.com.evil.example/photo/88.jpg"></a>
  <a href="/photos/aurora-borealis-54321/" aria-label="Aurora borealis">
    <img src="https://pixabay.com/static/img/blank.gif"
         data-lazy-srcset="https://cdn.pixabay.com/photo/2023/54321_640.jpg 1x,
                           https://cdn.pixabay.com/photo/2023/54321_1280.jpg 2x"
         alt="Aurora alt">
  </a>
  <a href="/photos/duplicate-54321/"><img src="https://cdn.pixabay.com/photo/2023/dup.jpg"></a>
  <a href="/en/photos/winter-sky-98765/">
    <img data-lazy="https://cdn.pixabay.com/photo/2023/98765_640.jpg" alt="Winter sky">
  </a>
</main>"""

ALLOW_ROBOTS = "User-agent: *\nDisallow: /*.com\n"
DENY_ROBOTS = "User-agent: *\nDisallow: /images/search/\n"


def html_response(html: str, status_code: int = 200, **headers) -> httpx.Response:
    return httpx.Response(
        status_code, text=html, headers={"Content-Type": "text/html", **headers}
    )


class PixabayWebParserTest(unittest.TestCase):
    def test_filters_sponsored_and_placeholders_and_selects_best_rendition(self):
        photos = PixabayWebClient.parse_images(PIXABAY_HTML)
        self.assertEqual([photo.id for photo in photos], ["54321", "98765"])
        self.assertEqual(
            photos[0].url_page, "https://pixabay.com/photos/aurora-borealis-54321/"
        )
        self.assertEqual(
            photos[0].url_original,
            "https://cdn.pixabay.com/photo/2023/54321_1280.jpg",
        )
        self.assertEqual(
            photos[0].url_thumb, "https://cdn.pixabay.com/photo/2023/54321_640.jpg"
        )
        self.assertEqual(photos[0].title, "Aurora borealis")
        self.assertEqual(photos[1].title, "Winter sky")
        self.assertEqual(len(PixabayWebClient.parse_images(PIXABAY_HTML, limit=0)), 1)
        self.assertEqual(len(PixabayWebClient.parse_images(PIXABAY_HTML, limit=1)), 1)

    def test_empty_search_is_distinct_from_challenge_or_unknown_layout(self):
        self.assertEqual(
            PixabayWebClient.parse_images(
                "<main><h1>Sorry, we couldn't find any matches</h1></main>"
            ),
            [],
        )
        for html in (
            "<title>Just a moment...</title>",
            "<main><img src='logo.svg'></main>",
        ):
            with (
                self.subTest(html=html),
                self.assertRaisesRegex(APIConnectionError, "No recognizable"),
            ):
                PixabayWebClient.parse_images(html)


class PixabayWebTransportTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = PixabayWebClient(
            cache=MemoryCache(), rate_limiter=AdaptiveRateLimiter(max_retries=0)
        )
        self.requests = []

    def transport(self, search_response, robots=ALLOW_ROBOTS):
        def handle(request):
            self.requests.append(request)
            if request.url.path == "/robots.txt":
                return httpx.Response(
                    200, text=robots, headers={"Content-Type": "text/plain"}
                )
            return search_response(request)

        return httpx.MockTransport(handle)

    async def test_keyless_fallback_encodes_term_and_reuses_cache(self):
        http = httpx.Client(
            transport=self.transport(lambda _: html_response(PIXABAY_HTML))
        )
        with (
            patch.dict("os.environ", {"PIXABAY_API_KEY": ""}),
            patch("stock_fetcher.clients.pixabay_web.httpx.Client", return_value=http),
            patch(
                "stock_fetcher.clients.pixabay_web.httpx.AsyncClient",
                side_effect=AssertionError("cache miss"),
            ),
        ):
            client = ClientFactory.get("pixabay", cache=MemoryCache())
            images = client.search("aurora borealis", limit=1, page=2)
            self.assertEqual(
                await client.asearch("aurora borealis", limit=1, page=2), images
            )
        self.assertEqual([img.id for img in images], ["54321"])
        request = self.requests[1]
        self.assertEqual(
            request.url.raw_path, b"/images/search/aurora%20borealis/?pagi=2"
        )
        self.assertEqual(dict(request.url.params), {"pagi": "2"})

    async def test_robots_disallow_prevents_search_request(self):
        def unexpected(_):
            self.fail("a disallowed search reached the transport")

        transport = self.transport(unexpected, robots=ALLOW_ROBOTS)
        with (
            patch(
                "stock_fetcher.clients.pixabay_web.httpx.Client",
                return_value=httpx.Client(transport=transport),
            ),
            self.assertRaisesRegex(WebSearchBlockedError, "robots.txt disallows"),
        ):
            self.client.search("spam.com")
        self.assertEqual([r.url.path for r in self.requests], ["/robots.txt"])

    async def test_cloudflare_challenge_raises_web_search_blocked_in_bulk_search(self):
        challenge = html_response(
            "<title>Just a moment...</title>",
            status_code=403,
            **{"cf-mitigated": "challenge"},
        )
        http = httpx.AsyncClient(transport=self.transport(lambda _: challenge))
        with (
            patch.dict("os.environ", {"PIXABAY_API_KEY": ""}),
            patch(
                "stock_fetcher.clients.pixabay_web.httpx.AsyncClient",
                return_value=http,
            ),
        ):
            outcomes = await ClientFactory.asearch_all_detailed(
                "aurora", providers=["pixabay"]
            )
        self.assertEqual(
            outcomes["pixabay"].status, ProviderSearchStatus.WEB_SEARCH_BLOCKED
        )

    async def test_redirects_are_rechecked_before_following(self):
        for target, error in (
            ("https://outside.example/images/search/aurora/", "redirected outside"),
            ("/images/search/private/", "robots.txt disallows"),
        ):
            with self.subTest(target=target):
                transport = self.transport(
                    lambda _: httpx.Response(302, headers={"Location": target}),
                    robots=ALLOW_ROBOTS + "Disallow: /images/search/private/\n",
                )
                self.requests.clear()
                with (
                    patch(
                        "stock_fetcher.clients.pixabay_web.httpx.AsyncClient",
                        return_value=httpx.AsyncClient(transport=transport),
                    ),
                    self.assertRaisesRegex(APIConnectionError, error),
                ):
                    await self.client.asearch("aurora")
                self.assertEqual(
                    [r.url.path for r in self.requests],
                    ["/robots.txt", "/images/search/aurora/"],
                )

    def test_http_failures_and_no_store_are_never_cached(self):
        responses = iter(
            (
                httpx.Response(500),
                httpx.Response(200, json={"not": "html"}),
                html_response(PIXABAY_HTML, **{"Cache-Control": "no-store"}),
                html_response(PIXABAY_HTML),
            )
        )
        transport = self.transport(lambda _: next(responses))
        for error in ("500", "did not return HTML"):
            with (
                patch(
                    "stock_fetcher.clients.pixabay_web.httpx.Client",
                    return_value=httpx.Client(transport=transport),
                ),
                self.assertRaisesRegex(APIConnectionError, error),
            ):
                self.client.search("aurora")
        for _ in range(2):
            with patch(
                "stock_fetcher.clients.pixabay_web.httpx.Client",
                return_value=httpx.Client(transport=transport),
            ):
                self.assertEqual(self.client.search("aurora")[0].id, "54321")
        self.assertEqual(self.client.search("aurora")[0].id, "54321")
        self.assertEqual(len(self.requests), 8)

    async def test_explicit_and_env_api_keys_use_only_the_api_even_when_rejected(self):
        def reject(request):
            self.requests.append(request)
            return httpx.Response(403)

        transport = httpx.MockTransport(reject)
        with (
            patch.dict("os.environ", {"PIXABAY_API_KEY": "env-key"}),
            patch(
                "stock_fetcher.clients.pixabay.httpx.Client",
                return_value=httpx.Client(transport=transport),
            ),
            patch(
                "stock_fetcher.clients.pixabay.httpx.AsyncClient",
                return_value=httpx.AsyncClient(transport=transport),
            ),
        ):
            with self.assertRaises(AuthenticationError):
                PixabayClient(api_key="explicit-key").search("forest")
            with self.assertRaises(AuthenticationError):
                await PixabayClient().asearch("forest")
        self.assertEqual([r.url.host for r in self.requests], ["pixabay.com"] * 2)
        self.assertEqual(
            [r.url.params["key"] for r in self.requests], ["explicit-key", "env-key"]
        )
