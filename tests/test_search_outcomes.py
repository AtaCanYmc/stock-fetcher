import asyncio
import csv
import json
import unittest
from io import StringIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
from typer.testing import CliRunner

from stock_fetcher import (
    APIConnectionError,
    AuthenticationError,
    ClientFactory,
    MemoryCache,
    MissingCredentialsError,
    ProviderSearchOutcome,
    ProviderSearchStatus,
    RateLimitExceededError,
    StockImage,
    WebSearchBlockedError,
)
from stock_fetcher.cli.main import app


class DetailedSearchTest(unittest.IsolatedAsyncioTestCase):
    async def test_statuses_keep_empty_successes_separate_and_hide_raw_errors(self):
        secret = "fake-secret-never-report"
        cases = {
            "pexels": (
                WebSearchBlockedError(secret),
                ProviderSearchStatus.WEB_SEARCH_BLOCKED,
            ),
            "pixabay": (
                MissingCredentialsError(secret),
                ProviderSearchStatus.MISSING_CREDENTIALS,
            ),
            "unsplash": (
                AuthenticationError(secret),
                ProviderSearchStatus.AUTHENTICATION_FAILED,
            ),
            "flickr": (
                RateLimitExceededError(secret),
                ProviderSearchStatus.RATE_LIMITED,
            ),
            "openverse": (
                APIConnectionError(secret),
                ProviderSearchStatus.UPSTREAM_ERROR,
            ),
            "wikimedia": (None, ProviderSearchStatus.EMPTY),
        }
        clients = {
            provider: SimpleNamespace(
                asearch=AsyncMock(return_value=[], side_effect=error)
            )
            for provider, (error, _) in cases.items()
        }

        with patch.object(
            ClientFactory, "get", side_effect=lambda name, **_: clients[name]
        ):
            outcomes = await ClientFactory.asearch_all_detailed(
                "forest", providers=[" PEXELS ", "unknown", *cases, "pexels"]
            )
        self.assertEqual(list(outcomes), ["pexels", "unknown", *list(cases)[1:]])
        self.assertEqual(
            outcomes["unknown"].status, ProviderSearchStatus.UNKNOWN_PROVIDER
        )
        for provider, (_, status) in cases.items():
            with self.subTest(provider=provider):
                self.assertEqual(outcomes[provider], ProviderSearchOutcome(status))
                clients[provider].asearch.assert_awaited_once()
        self.assertNotIn(secret, repr(outcomes))

    async def test_requests_are_concurrent_and_legacy_api_keeps_only_images(self):
        image = StockImage(id="1", source="wikimedia", url_page="", url_original="")
        started = asyncio.Event()

        async def photos(*_args, **_kwargs):
            await started.wait()
            return [image]

        async def empty(*_args, **_kwargs):
            started.set()
            return []

        clients = {
            "wikimedia": SimpleNamespace(asearch=AsyncMock(side_effect=photos)),
            "openverse": SimpleNamespace(asearch=AsyncMock(side_effect=empty)),
        }
        cache = MemoryCache()
        with (
            patch.dict("os.environ", {"OPENVERSE_API_KEY": "provider-env"}),
            patch.object(
                ClientFactory, "get", side_effect=lambda name, **_: clients[name]
            ) as get,
        ):
            params = dict(
                limit=1, page=3, cursor="p2", cache=cache, providers=list(clients)
            )
            outcomes = await asyncio.wait_for(
                ClientFactory.asearch_all_detailed(" forest ", **params), timeout=2
            )
            self.assertEqual(
                outcomes["wikimedia"],
                ProviderSearchOutcome(ProviderSearchStatus.SUCCESS, [image]),
            )
            self.assertEqual(outcomes["openverse"].status, ProviderSearchStatus.EMPTY)
            self.assertEqual(
                get.call_args_list[1].kwargs,
                {"api_key": "provider-env", "cache": cache},
            )
            clients["wikimedia"].asearch.assert_awaited_once_with(
                "forest", limit=1, page=3, cursor="p2"
            )
            legacy = await ClientFactory.asearch_all("forest", **params)
        self.assertEqual(legacy, {"wikimedia": [image]})

    async def test_explicit_keys_override_env_and_unexpected_errors_stay_local(self):
        cases = (
            (
                httpx.ConnectError("untrusted details"),
                ProviderSearchStatus.UPSTREAM_ERROR,
            ),
            (asyncio.TimeoutError(), ProviderSearchStatus.UPSTREAM_ERROR),
            (TimeoutError(), ProviderSearchStatus.UPSTREAM_ERROR),
            (ValueError("invalid upstream payload"), ProviderSearchStatus.ERROR),
        )
        for error, status in cases:
            with (
                self.subTest(status=status),
                patch.dict("os.environ", {"OPENVERSE_API_KEY": "provider-env"}),
                patch.object(
                    ClientFactory,
                    "get",
                    return_value=SimpleNamespace(asearch=AsyncMock(side_effect=error)),
                ) as get,
            ):
                outcomes = await ClientFactory.asearch_all_detailed(
                    "forest",
                    api_keys={" OPENVERSE ": "explicit"},
                    providers=["openverse"],
                )
                self.assertEqual(outcomes["openverse"], ProviderSearchOutcome(status))
                get.assert_called_once_with("openverse", api_key="explicit", cache=None)

    async def test_empty_provider_selection_and_blank_term_make_no_requests(self):
        with patch.object(ClientFactory, "get") as get:
            self.assertEqual(
                await ClientFactory.asearch_all_detailed("forest", providers=[]), {}
            )
            with self.assertRaisesRegex(ValueError, "Search term cannot be empty"):
                await ClientFactory.asearch_all_detailed(" \0 ")
            self.assertEqual(await ClientFactory.asearch_all(" \0 "), {})
        get.assert_not_called()

    async def test_legacy_empty_provider_list_still_selects_all(self):
        with patch.object(
            ClientFactory, "asearch_all_detailed", return_value={}
        ) as search:
            self.assertEqual(
                await ClientFactory.asearch_all("forest", providers=[]), {}
            )
        self.assertIsNone(search.await_args.kwargs["providers"])

    async def test_cancellation_propagates(self):
        started = asyncio.Event()
        stopped = asyncio.Event()

        async def pending(*_args, **_kwargs):
            started.set()
            try:
                await asyncio.Future()
            finally:
                stopped.set()

        with patch.object(
            ClientFactory, "get", return_value=SimpleNamespace(asearch=pending)
        ):
            task = asyncio.create_task(
                ClientFactory.asearch_all_detailed("forest", providers=["wikimedia"])
            )
            await asyncio.wait_for(started.wait(), timeout=2)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertTrue(stopped.is_set())


class SearchOutcomeCLITest(unittest.TestCase):
    def setUp(self):
        self.runner = CliRunner()

    def test_total_failure_has_nonzero_exit_and_no_machine_output(self):
        outcomes = {
            "pixabay": ProviderSearchOutcome(ProviderSearchStatus.MISSING_CREDENTIALS),
            "wikimedia": ProviderSearchOutcome(ProviderSearchStatus.UPSTREAM_ERROR),
        }
        with patch.object(ClientFactory, "asearch_all_detailed", return_value=outcomes):
            result = self.runner.invoke(app, ["search", "all", "forest", "-f", "json"])
        self.assertEqual(result.exit_code, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("pixabay: API credentials are missing.", result.stderr)
        self.assertIn("wikimedia: Upstream request failed.", result.stderr)
        self.assertIn("No provider completed", result.stderr)

    def test_empty_success_with_failed_peer_is_distinct_from_total_failure(self):
        outcomes = {
            "wikimedia": ProviderSearchOutcome(ProviderSearchStatus.EMPTY),
            "flickr": ProviderSearchOutcome(ProviderSearchStatus.RATE_LIMITED),
        }
        with patch.object(ClientFactory, "asearch_all_detailed", return_value=outcomes):
            for output_format in ("json", "csv", "urls"):
                with self.subTest(output_format=output_format):
                    result = self.runner.invoke(
                        app, ["find", "forest", "-f", output_format, "--download"]
                    )
                    self.assertEqual(result.exit_code, 0)
                    self.assertIn("wikimedia: No matching images.", result.stderr)
                    self.assertIn("flickr: Rate limit exceeded.", result.stderr)
                    if output_format == "json":
                        self.assertEqual(json.loads(result.stdout), [])
                    elif output_format == "csv":
                        self.assertEqual(
                            list(csv.reader(StringIO(result.stdout))),
                            [["id", "source", "url_page", "url_original", "title"]],
                        )
                    else:
                        self.assertEqual(result.stdout, "")

    def test_batch_download_progress_does_not_pollute_machine_results(self):
        image = StockImage(
            id="1",
            source="wikimedia",
            url_page="",
            url_original="https://example.com/photo.jpg",
        )
        with (
            patch.object(
                ClientFactory,
                "asearch_all_detailed",
                return_value={
                    "wikimedia": ProviderSearchOutcome(
                        ProviderSearchStatus.SUCCESS, [image]
                    )
                },
            ),
            patch("stock_fetcher.cli.main._download_single_image") as download,
        ):
            result = self.runner.invoke(
                app, ["find", "forest", "-f", "json", "--download"]
            )
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(json.loads(result.stdout), [image.to_dict()])
        self.assertIn("Downloading", result.stderr)
        download.assert_called_once()

    def test_blank_query_fails_before_any_provider_is_called(self):
        with patch.object(ClientFactory, "get") as get:
            result = self.runner.invoke(app, ["find", "  ", "-f", "json"])
        self.assertEqual(result.exit_code, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("Validation Error: Search term cannot be empty.", result.stderr)
        get.assert_not_called()
