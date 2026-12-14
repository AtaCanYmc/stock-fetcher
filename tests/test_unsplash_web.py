import unittest
from unittest.mock import patch

import httpx

from stock_fetcher import (
    APIConnectionError,
    AuthenticationError,
    ClientFactory,
    MemoryCache,
    ProviderSearchStatus,
    UnsplashClient,
    UnsplashWebClient,
    WebSearchBlockedError,
)
from stock_fetcher.rate_limit import AdaptiveRateLimiter

UNSPLASH_HTML = """<main>
  <figure>
    <a href="/@paid_author">Paid Author</a>
    <a href="/plus?referrer=%2Fphotos%2Fpaid-12345678901">Plus</a>
    <a href="/photos/paid-photo-12345678901" title="Paid photo">
      <img src="https://plus.unsplash.com/premium_photo-1673254850380-ff70514979fe?w=1000" alt="Paid photo">
    </a>
  </figure>
  <figure>
    <a href="https://outside.example/photos/evil-11111111111">
      <img src="https://images.unsplash.com/photo-1?w=800" alt="Outside">
    </a>
  </figure>
  <figure>
    <a href="/photos/bad-host-22222222222">
      <img src="https://images.unsplash.com.evil.example/photo-2?w=800" alt="Evil host">
    </a>
  </figure>
  <figure>
    <a href="/photos/a-vase-with-flowers-KUQwuuJHU-o">
      <img srcset="https://images.unsplash.com/photo-111?w=400 400w,
                   https://images.unsplash.com/photo-111?w=1200 1200w"
           src="https://images.unsplash.com/photo-111?w=800"
           alt="Vase with flowers">
    </a>
  </figure>
  <figure>
    <a href="/@olly_p">Olly P</a>
    <a href="/photos/a-vase-with-flowers-KUQwuuJHU-o" title="Vase title">
      <img src="https://images.unsplash.com/profile-999?w=64" alt="Go to Olly's profile">
      <img src="https://images.unsplash.com/photo-111?w=1080" alt="Vase with flowers">
    </a>
    <a href="https://unsplash.com/photos/KUQwuuJHU-o/download?force=true">Download</a>
  </figure>
  <figure>
    <a href="/@lightscape">Lightscape</a>
    <a href="/photos/northern-lights-LtnPejWDSAY" title="Northern lights">
      <img src="https://images.unsplash.com/profile-123?w=64" alt="Profile">
      <img data-src="https://images.unsplash.com/photo-222?w=1000" alt="Northern lights">
    </a>
    <a href="https://unsplash.com/photos/LtnPejWDSAY/download?force=true">Download</a>
  </figure>
</main>"""

ALLOW_ROBOTS = "User-agent: *\nAllow: /s/photos/\n"
DENY_ROBOTS = "User-agent: *\nDisallow: /s/photos/\n"


def html_response(html: str, status_code: int = 200, **headers) -> httpx.Response:
    return httpx.Response(
        status_code, text=html, headers={"Content-Type": "text/html", **headers}
    )


class UnsplashWebParserTest(unittest.TestCase):
    def test_filters_plus_and_avatars_merges_responsive_figures_and_hyphen_ids(self):
        photos = UnsplashWebClient.parse_images(UNSPLASH_HTML)
        self.assertEqual([photo.id for photo in photos], ["KUQwuuJHU-o", "LtnPejWDSAY"])
        self.assertEqual(
            photos[0].url_page,
            "https://unsplash.com/photos/a-vase-with-flowers-KUQwuuJHU-o",
        )
        self.assertEqual(
            photos[0].url_original, "https://images.unsplash.com/photo-111?w=1200"
        )
        self.assertEqual(
            photos[0].url_thumb, "https://images.unsplash.com/photo-111?w=400"
        )
        self.assertEqual(photos[0].title, "Vase with flowers")
        self.assertEqual(photos[0].author, "Olly P")
        self.assertEqual(photos[1].author, "Lightscape")
        self.assertEqual(len(UnsplashWebClient.parse_images(UNSPLASH_HTML, limit=0)), 1)
        self.assertEqual(len(UnsplashWebClient.parse_images(UNSPLASH_HTML, limit=1)), 1)

    def test_empty_search_is_distinct_from_unknown_layout_or_challenge(self):
        empty_nav = '<main><a data-testid="search-nav-link-photos">Photos 0</a></main>'
        empty_heading = "<main><h1>No photos found</h1></main>"
        self.assertEqual(UnsplashWebClient.parse_images(empty_nav), [])
        self.assertEqual(UnsplashWebClient.parse_images(empty_heading), [])
        for html in (
            "<title>Just a moment...</title>",
            "<main><img src='logo.svg'></main>",
        ):
            with (
                self.subTest(html=html),
                self.assertRaisesRegex(APIConnectionError, "No recognizable"),
            ):
                UnsplashWebClient.parse_images(html)

    def test_host_parsing_avoids_url_substring_false_positives(self):
        from stock_fetcher.clients._web import is_cloudflare_challenge

        self.assertTrue(
            is_cloudflare_challenge(
                httpx.Response(403, headers={"cf-mitigated": "challenge"})
            )
        )
        self.assertTrue(
            is_cloudflare_challenge(
                httpx.Response(403, text="<title>Just a moment...</title>")
            )
        )
        self.assertTrue(
            is_cloudflare_challenge(
                httpx.Response(
                    403,
                    text='<script src="https://challenges.cloudflare.com/turnstile/v0/api.js"></script>',
                )
            )
        )
        self.assertFalse(
            is_cloudflare_challenge(
                httpx.Response(
                    403,
                    text='<script src="https://evil.example/?next=challenges.cloudflare.com"></script>',
                )
            )
        )

        benign_html = """<main>
          <figure>
            <a href="/photos/free-pic-AbCdEfGhIjK" title="Free pic">
              <img src="https://images.unsplash.com/photo-999?ref=plus.unsplash.com" alt="Free pic">
            </a>
          </figure>
        </main>"""
        photos = UnsplashWebClient.parse_images(benign_html)
        self.assertEqual([p.id for p in photos], ["AbCdEfGhIjK"])


class UnsplashWebTransportTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = UnsplashWebClient(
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

    async def test_keyless_fallback_uses_license_free_and_reuses_cache(self):
        http = httpx.Client(
            transport=self.transport(lambda _: html_response(UNSPLASH_HTML))
        )
        with (
            patch.dict("os.environ", {"UNSPLASH_API_KEY": ""}),
            patch("stock_fetcher.clients.unsplash_web.httpx.Client", return_value=http),
            patch(
                "stock_fetcher.clients.unsplash_web.httpx.AsyncClient",
                side_effect=AssertionError("cache miss"),
            ),
        ):
            client = ClientFactory.get("unsplash", cache=MemoryCache())
            images = client.search("café flowers", limit=1)
            self.assertEqual(await client.asearch("café flowers", limit=1), images)
        self.assertEqual([img.id for img in images], ["KUQwuuJHU-o"])
        request = self.requests[1]
        self.assertEqual(
            request.url.raw_path, b"/s/photos/caf%C3%A9-flowers?license=free"
        )
        self.assertEqual(dict(request.url.params), {"license": "free"})
        self.assertNotIn("Authorization", request.headers)

    async def test_robots_disallow_blocks_before_search_request(self):
        def unexpected(_):
            self.fail("a disallowed search reached the transport")

        transport = self.transport(unexpected, robots=DENY_ROBOTS)
        with (
            patch(
                "stock_fetcher.clients.unsplash_web.httpx.Client",
                return_value=httpx.Client(transport=transport),
            ),
            self.assertRaisesRegex(WebSearchBlockedError, "robots.txt disallows"),
        ):
            self.client.search("aurora borealis")
        self.assertEqual([r.url.path for r in self.requests], ["/robots.txt"])

    async def test_redirects_are_rechecked_before_following(self):
        for target, error in (
            ("https://outside.example/s/photos/aurora", "redirected outside"),
            ("/s/photos/private", "robots.txt disallows"),
        ):
            with self.subTest(target=target):
                transport = self.transport(
                    lambda _: httpx.Response(302, headers={"Location": target}),
                    robots=ALLOW_ROBOTS + "Disallow: /s/photos/private\n",
                )
                self.requests.clear()
                with (
                    patch(
                        "stock_fetcher.clients.unsplash_web.httpx.AsyncClient",
                        return_value=httpx.AsyncClient(transport=transport),
                    ),
                    self.assertRaisesRegex(APIConnectionError, error),
                ):
                    await self.client.asearch("aurora")
                self.assertEqual(
                    [r.url.path for r in self.requests],
                    ["/robots.txt", "/s/photos/aurora"],
                )

    async def test_cloudflare_challenge_maps_to_web_search_blocked(self):
        challenge = html_response(
            "<title>Just a moment...</title>",
            status_code=403,
            **{"cf-mitigated": "challenge"},
        )
        http = httpx.AsyncClient(transport=self.transport(lambda _: challenge))
        with (
            patch.dict("os.environ", {"UNSPLASH_API_KEY": ""}),
            patch(
                "stock_fetcher.clients.unsplash_web.httpx.AsyncClient",
                return_value=http,
            ),
        ):
            outcomes = await ClientFactory.asearch_all_detailed(
                "aurora", providers=["unsplash"]
            )
        self.assertEqual(
            outcomes["unsplash"].status, ProviderSearchStatus.WEB_SEARCH_BLOCKED
        )

    def test_http_failures_and_no_store_are_never_cached(self):
        responses = iter(
            (
                httpx.Response(500),
                httpx.Response(200, json={"not": "html"}),
                html_response(UNSPLASH_HTML, **{"Cache-Control": "no-store"}),
                html_response(UNSPLASH_HTML),
            )
        )
        transport = self.transport(lambda _: next(responses))
        for error in ("500", "did not return HTML"):
            with (
                patch(
                    "stock_fetcher.clients.unsplash_web.httpx.Client",
                    return_value=httpx.Client(transport=transport),
                ),
                self.assertRaisesRegex(APIConnectionError, error),
            ):
                self.client.search("aurora")
        for _ in range(2):
            with patch(
                "stock_fetcher.clients.unsplash_web.httpx.Client",
                return_value=httpx.Client(transport=transport),
            ):
                self.assertEqual(self.client.search("aurora")[0].id, "KUQwuuJHU-o")
        self.assertEqual(self.client.search("aurora")[0].id, "KUQwuuJHU-o")
        self.assertEqual(len(self.requests), 8)

    def test_invalid_robots_response_does_not_trigger_search(self):
        def block(request):
            self.requests.append(request)
            return html_response("<title>Just a moment...</title>")

        http = httpx.Client(transport=httpx.MockTransport(block))
        with (
            patch("stock_fetcher.clients.unsplash_web.httpx.Client", return_value=http),
            self.assertRaisesRegex(
                APIConnectionError, "robots.txt did not return plain text"
            ),
        ):
            self.client.search("aurora")
        self.assertEqual([r.url.path for r in self.requests], ["/robots.txt"])

    async def test_explicit_and_env_api_keys_use_only_the_api_even_when_rejected(self):
        def reject(request):
            self.requests.append(request)
            return httpx.Response(403)

        transport = httpx.MockTransport(reject)
        with (
            patch.dict("os.environ", {"UNSPLASH_API_KEY": "env-key"}),
            patch(
                "stock_fetcher.clients.unsplash.httpx.Client",
                return_value=httpx.Client(transport=transport),
            ),
            patch(
                "stock_fetcher.clients.unsplash.httpx.AsyncClient",
                return_value=httpx.AsyncClient(transport=transport),
            ),
        ):
            with self.assertRaises(AuthenticationError):
                UnsplashClient(api_key="explicit-key").search("forest")
            with self.assertRaises(AuthenticationError):
                await UnsplashClient().asearch("forest")
        self.assertEqual([r.url.host for r in self.requests], ["api.unsplash.com"] * 2)
        self.assertEqual(
            [r.url.params["client_id"] for r in self.requests],
            ["explicit-key", "env-key"],
        )
