import asyncio
import json
import sys
import tempfile
import unittest
from importlib.metadata import EntryPoint, EntryPoints
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup
from typer.testing import CliRunner

from stock_fetcher import (
    PROVIDER_ENTRY_POINT_GROUP,
    APIConnectionError,
    ClientFactory,
    HTTPProviderClient,
    MemoryCache,
    ProviderAuth,
    ProviderClient,
    ProviderPluginError,
    ProviderSearchStatus,
    SearchPage,
    SearchRequest,
    StockImage,
)
from stock_fetcher.cli.main import app
from stock_fetcher.mcp.server import search_images


class GalleryClient(HTTPProviderClient):
    name = "gallery-fixture"
    api_key_env = "GALLERY_TOKEN"
    auth = ProviderAuth.OPTIONAL
    access_mode = "HTML Scraper"
    _pagination_max_limit = 2

    def build_request(self, query):
        return "https://gallery.example/search", {
            "params": {"q": query.term, "page": query.page, "limit": query.limit},
            "headers": {"Authorization": query.api_key},
        }

    def parse_response(self, response, query):
        return [
            StockImage(
                id=tag["data-id"],
                source=self.name,
                url_page="https://gallery.example/1",
                url_original=tag["src"],
            )
            for tag in BeautifulSoup(response.text, "html.parser").select(
                "img[data-id][src]"
            )
        ][: query.limit]


class BrokenConstructor(GalleryClient):
    name = "broken-constructor"

    def __init__(self):
        super().__init__()


class BrokenResults(GalleryClient):
    name = "broken-results"

    def fetch_page(self, query):
        return SearchPage(["not an image"])


def gallery_response(cache_control="max-age=10"):
    return httpx.Response(
        200,
        headers={"Cache-Control": cache_control},
        text='<img data-id="17" src="https://gallery.example/17.jpg">',
        request=httpx.Request("GET", "https://gallery.example/search"),
    )


class ProviderPluginTest(unittest.TestCase):
    def setUp(self):
        clients = patch.object(ClientFactory, "_clients", dict(ClientFactory._clients))
        clients.start()
        self.addCleanup(clients.stop)

    def test_core_clients_use_the_template_without_scanning_plugin_metadata(self):
        with patch(
            "stock_fetcher.factory.metadata.entry_points", side_effect=AssertionError
        ):
            for name in (
                "pexels",
                "pixabay",
                "unsplash",
                "flickr",
                "wikimedia",
                "openverse",
            ):
                self.assertIsInstance(ClientFactory.get(name), ProviderClient)

    def test_process_registration_checks_conflicts_names_and_constructor(self):
        ClientFactory.register(GalleryClient)
        ClientFactory.register(GalleryClient)
        self.assertIsInstance(ClientFactory.get(" GALLERY-FIXTURE "), GalleryClient)

        for candidate in (
            ProviderClient,
            BrokenConstructor,
            type("Reserved", (GalleryClient,), {"name": "all"}),
            type("Conflict", (GalleryClient,), {"name": "pexels"}),
        ):
            with (
                self.subTest(candidate=candidate),
                self.assertRaises(ProviderPluginError),
            ):
                ClientFactory.register(candidate)

    def test_installed_metadata_drives_sdk_cli_and_mcp(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            distribution = root / "gallery_fixture-1.0.dist-info"
            distribution.mkdir()
            (distribution / "entry_points.txt").write_text(
                f"[{PROVIDER_ENTRY_POINT_GROUP}]\n{GalleryClient.name} = {__name__}:GalleryClient\n",
                encoding="utf-8",
            )
            (distribution / "METADATA").write_text(
                "Name: gallery-fixture\nVersion: 1.0\n", encoding="utf-8"
            )
            with (
                patch.object(sys, "path", [directory, *sys.path]),
                patch.dict("os.environ", {"GALLERY_TOKEN": "fixture-token"}),
                patch.object(
                    httpx.Client, "get", return_value=gallery_response()
                ) as request,
            ):
                self.assertIn(GalleryClient.name, ClientFactory.provider_names())
                self.assertIsInstance(
                    ClientFactory.get(GalleryClient.name), GalleryClient
                )
                result = CliRunner().invoke(
                    app, ["search", GalleryClient.name, "sky", "-f", "json"]
                )
                self.assertEqual(result.exit_code, 0, result.output)
                self.assertEqual(json.loads(result.stdout)[0]["id"], "17")
                self.assertEqual(
                    request.call_args.kwargs["headers"]["Authorization"],
                    "fixture-token",
                )
                mcp_payload = json.loads(
                    search_images(provider=GalleryClient.name, term="sky")
                )
                self.assertEqual(mcp_payload["results"][0]["id"], "17")
                self.assertEqual(
                    request.call_args.kwargs["headers"]["Authorization"],
                    "fixture-token",
                )
                for command in ("providers", "keys", "version"):
                    listed = CliRunner().invoke(app, [command], terminal_width=140)
                    self.assertEqual(listed.exit_code, 0, listed.output)
                    self.assertIn(GalleryClient.name, listed.stdout)

    def test_broken_and_duplicate_entry_points_cannot_shadow_core_or_stop_other_plugins(
        self,
    ):
        def entry(name, value):
            return EntryPoint(name, value, PROVIDER_ENTRY_POINT_GROUP)

        entries = EntryPoints(
            (
                entry("pexels", "nonexistent_provider_module:Client"),
                entry("broken", "nonexistent_provider_module:Client"),
                entry("duplicate", f"{__name__}:GalleryClient"),
                entry("DUPLICATE", f"{__name__}:GalleryClient"),
                entry("mismatch", f"{__name__}:GalleryClient"),
                entry("all", f"{__name__}:GalleryClient"),
                entry(GalleryClient.name, f"{__name__}:GalleryClient"),
            )
        )
        with (
            patch("stock_fetcher.factory.metadata.entry_points", return_value=entries),
            patch.object(httpx.AsyncClient, "get", return_value=gallery_response()),
        ):
            self.assertEqual(ClientFactory.get("pexels").name, "pexels")
            self.assertNotIn("all", ClientFactory.provider_names())
            for name, pattern in (
                ("broken", "Could not load"),
                ("duplicate", "Multiple installed"),
                ("mismatch", "matching lowercase name"),
            ):
                with (
                    self.subTest(name=name),
                    self.assertRaisesRegex(ProviderPluginError, pattern),
                ):
                    ClientFactory.get(name)
            outcomes = asyncio.run(
                ClientFactory.asearch_all_detailed(
                    "sky", providers=["broken", GalleryClient.name, "duplicate"]
                )
            )
            self.assertEqual(outcomes["broken"].status, ProviderSearchStatus.ERROR)
            self.assertEqual(outcomes["duplicate"].status, ProviderSearchStatus.ERROR)
            self.assertEqual(
                outcomes[GalleryClient.name].status, ProviderSearchStatus.SUCCESS
            )
            listed = CliRunner().invoke(app, ["providers"], terminal_width=140)
            self.assertEqual(listed.exit_code, 0)
            self.assertIn("Unavailable", listed.stdout)

    def test_common_template_shares_cache_pagination_and_credential_identity(self):
        cache = MemoryCache()
        client = GalleryClient(api_key="alpha", cache=cache)
        with (
            patch.object(httpx.Client, "get", return_value=gallery_response()) as sync,
            patch.object(
                httpx.AsyncClient, "get", return_value=gallery_response()
            ) as asynchronous,
        ):
            first = client.search_paginated("  sky  ", limit=50, cursor="p2")
            self.assertEqual(first.pagination.limit, 2)
            self.assertEqual(first.pagination.offset, 2)
            self.assertEqual(
                asyncio.run(client.asearch("sky", limit=2, page=2)), first.items
            )
            asynchronous.assert_not_called()
            client.api_key = "beta"
            self.assertEqual(
                asyncio.run(client.asearch("sky", limit=2, page=2)), first.items
            )
        self.assertEqual(
            sync.call_args.kwargs["params"], {"q": "sky", "page": 2, "limit": 2}
        )
        asynchronous.assert_awaited_once()

    def test_invalid_results_and_http_errors_are_handled_without_exposing_credentials(
        self,
    ):
        ClientFactory.register(BrokenResults)
        with self.assertRaisesRegex(ProviderPluginError, "must return a SearchPage"):
            ClientFactory.get("broken-results").search("sky")
        secret = "api key/+!"
        query = SearchRequest("sky", 1, 1, 0, secret)
        self.assertNotIn(secret, repr(query))
        with patch.object(
            httpx.Client,
            "get",
            side_effect=httpx.ReadTimeout(f"{secret} {quote_plus(secret)}"),
        ):
            with self.assertRaises(APIConnectionError) as caught:
                GalleryClient(api_key=secret).search("sky")
        self.assertNotIn(secret, str(caught.exception))
        self.assertNotIn(quote_plus(secret), str(caught.exception))
