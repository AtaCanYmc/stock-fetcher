import csv
import json
import os
import sys
import tempfile
import unittest
from io import StringIO
from unittest.mock import MagicMock, patch

from typer.testing import CliRunner

# Ensure local src directory takes precedence
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))

from stock_fetcher.cli.main import app
from stock_fetcher.factory import ProviderSearchOutcome, ProviderSearchStatus
from stock_fetcher.mcp.server import search_images
from stock_fetcher.models import StockImage


class EndToEndCLITest(unittest.TestCase):
    """End-to-end tests for the stock-fetcher CLI commands and MCP interface."""

    def setUp(self):
        self.runner = CliRunner()

    @staticmethod
    def _combined_output(result) -> str:
        """Extract output handling both mix_stderr=True and mix_stderr=False."""
        output = result.stdout or ""
        try:
            if result.stderr:
                output += "\n" + result.stderr
        except ValueError:
            pass
        return output

    def test_e2e_cli_version(self):
        result = self.runner.invoke(app, ["version"])
        self.assertEqual(result.exit_code, 0)
        self.assertIn("stock-fetcher version", result.stdout)
        self.assertIn("Python:", result.stdout)
        self.assertIn("Available Providers", result.stdout)

    def test_e2e_cli_providers(self):
        result = self.runner.invoke(app, ["providers"])
        self.assertEqual(result.exit_code, 0)
        self.assertIn("Supported Providers", result.stdout)
        self.assertIn("wikimedia", result.stdout.lower())
        self.assertIn("openverse", result.stdout.lower())
        self.assertIn("pexels", result.stdout.lower())
        self.assertIn("pixabay", result.stdout.lower())
        self.assertIn("unsplash", result.stdout.lower())
        self.assertIn("flickr", result.stdout.lower())

    def test_e2e_cli_keys(self):
        result = self.runner.invoke(app, ["keys"])
        self.assertEqual(result.exit_code, 0)
        self.assertIn("Environment API Key Status", result.stdout)
        self.assertIn("PIXABAY_API_KEY", result.stdout)
        self.assertIn("PEXELS_API_KEY", result.stdout)
        self.assertIn("UNSPLASH_API_KEY", result.stdout)

    def test_e2e_cli_search_json_format(self):
        sample_img = StockImage(
            id="101",
            source="wikimedia",
            url_page="https://commons.wikimedia.org/wiki/File:Test.jpg",
            url_original="https://upload.wikimedia.org/test.jpg",
            title="Test Alps Peak",
            author="Photographer One",
        )

        with patch(
            "stock_fetcher.clients.wikimedia.WikimediaClient.search",
            return_value=[sample_img],
        ):
            result = self.runner.invoke(
                app,
                ["search", "wikimedia", "alps", "--limit", "1", "-f", "json"],
            )
            self.assertEqual(result.exit_code, 0)
            data = json.loads(result.stdout)
            self.assertIsInstance(data, list)
            self.assertEqual(len(data), 1)
            self.assertEqual(data[0]["id"], "101")
            self.assertEqual(data[0]["source"], "wikimedia")
            self.assertEqual(
                data[0]["url_original"], "https://upload.wikimedia.org/test.jpg"
            )

    def test_e2e_cli_search_csv_format(self):
        sample_img = StockImage(
            id="202",
            source="openverse",
            url_page="https://openverse.org/image/202",
            url_original="https://openverse.org/202.jpg",
            title="Nordic Fjord",
        )

        with patch(
            "stock_fetcher.clients.openverse.OpenverseClient.search",
            return_value=[sample_img],
        ):
            result = self.runner.invoke(
                app,
                ["search", "openverse", "fjord", "--limit", "1", "-f", "csv"],
            )
            self.assertEqual(result.exit_code, 0)
            lines = [
                line.strip()
                for line in result.stdout.strip().splitlines()
                if line.strip()
            ]
            reader = list(csv.reader(lines))
            self.assertGreaterEqual(len(reader), 2)
            self.assertEqual(
                reader[0], ["id", "source", "url_page", "url_original", "title"]
            )
            self.assertEqual(reader[1][0], "202")
            self.assertEqual(reader[1][1], "openverse")

    def test_e2e_cli_search_urls_format(self):
        sample_img = StockImage(
            id="303",
            source="flickr",
            url_page="https://flickr.com/303",
            url_original="https://live.staticflickr.com/303_b.jpg",
            title="Glacial Basin",
        )

        with patch(
            "stock_fetcher.clients.flickr.FlickrClient.search",
            return_value=[sample_img],
        ):
            result = self.runner.invoke(
                app,
                ["search", "flickr", "lake", "--limit", "1", "-f", "urls"],
            )
            self.assertEqual(result.exit_code, 0)
            self.assertIn("https://live.staticflickr.com/303_b.jpg", result.stdout)

    def test_e2e_cli_search_pagination_forwarding(self):
        mock_search = MagicMock(return_value=[])
        with patch(
            "stock_fetcher.clients.wikimedia.WikimediaClient.search", mock_search
        ):
            self.runner.invoke(
                app,
                ["search", "wikimedia", "mountain", "--limit", "10", "--page", "3"],
            )
            self.assertTrue(mock_search.called)
            args, kwargs = mock_search.call_args
            self.assertEqual(kwargs.get("page"), 3)
            self.assertEqual(kwargs.get("limit"), 10)

    def test_empty_search_keeps_stdout_machine_readable(self):
        base_columns = ["id", "source", "url_page", "url_original", "title"]
        cases = (
            ("JSON", [], "[]\n"),
            ("csv", [], ",".join(base_columns) + "\n"),
            (
                "csv",
                ["--include-license"],
                ",".join([*base_columns, "license", "license_url", "attribution"])
                + "\n",
            ),
            ("urls", [], ""),
        )
        with patch(
            "stock_fetcher.clients.wikimedia.WikimediaClient.search", return_value=[]
        ):
            for format_name, flags, expected in cases:
                with self.subTest(format=format_name, flags=flags):
                    result = self.runner.invoke(
                        app, ["search", "wikimedia", "empty", "-f", format_name, *flags]
                    )
                    self.assertEqual(result.exit_code, 0)
                    self.assertEqual(result.stdout.replace("\r\n", "\n"), expected)
                    self.assertEqual(result.stderr, "")
            result = self.runner.invoke(app, ["search", "wikimedia", "empty"])
            self.assertIn("No images found", result.stdout)

    def test_machine_output_handles_special_csv_characters_and_url_fallback(self):
        sample = StockImage(
            id="edge-1",
            source="wikimedia",
            url_page="https://example.test/page",
            url_original="N/A",
            title='Kıyı, "gece"\nLake',
        )
        with patch(
            "stock_fetcher.clients.wikimedia.WikimediaClient.search",
            return_value=[sample],
        ):
            csv_result = self.runner.invoke(
                app, ["search", "wikimedia", "lake", "-f", "csv", "--include-license"]
            )
            url_result = self.runner.invoke(
                app, ["search", "wikimedia", "lake", "-f", "urls"]
            )
        self.assertEqual(csv_result.exit_code, 0)
        row = next(csv.DictReader(StringIO(csv_result.stdout, newline="")))
        self.assertEqual(row["title"], sample.title)
        self.assertEqual(
            (row["license"], row["license_url"], row["attribution"]), ("", "", "")
        )
        self.assertEqual(url_result.exit_code, 0)
        self.assertEqual(url_result.stdout, sample.url_page + "\n")

    def test_e2e_cli_find_command(self):
        sample_img = StockImage(
            id="404",
            source="wikimedia",
            url_page="https://commons.wikimedia.org/wiki/File:Matterhorn.jpg",
            url_original="https://upload.wikimedia.org/matterhorn.jpg",
            title="Matterhorn Sunrise",
        )

        with patch(
            "stock_fetcher.factory.ClientFactory.asearch_all_detailed",
            return_value={
                "wikimedia": ProviderSearchOutcome(
                    ProviderSearchStatus.SUCCESS, [sample_img]
                ),
                "pexels": ProviderSearchOutcome(
                    ProviderSearchStatus.WEB_SEARCH_BLOCKED
                ),
                "pixabay": ProviderSearchOutcome(
                    ProviderSearchStatus.MISSING_CREDENTIALS
                ),
                "openverse": ProviderSearchOutcome(ProviderSearchStatus.EMPTY),
            },
        ):
            result = self.runner.invoke(
                app, ["find", "matterhorn", "--limit", "1", "-f", "json"]
            )
            self.assertEqual(result.exit_code, 0)
            data = json.loads(result.stdout)
            self.assertEqual(len(data), 1)
            self.assertEqual(data[0]["id"], "404")
            self.assertIn("pexels: Web search is disallowed", result.stderr)
            self.assertIn("pixabay: API credentials are missing.", result.stderr)
            self.assertIn("openverse: No matching images.", result.stderr)

    @patch("stock_fetcher.cli.main._validate_safe_public_host")
    def test_e2e_cli_download_command_and_traversal_defense(self, mock_val):
        with tempfile.TemporaryDirectory() as tmp_dir:
            # 1. Successful download mock
            mock_resp = MagicMock()
            mock_resp.headers = {"content-length": str(len(b"fake_image_bytes"))}
            mock_resp.iter_content = lambda chunk_size: [b"fake_image_bytes"]
            mock_resp.raise_for_status = MagicMock()
            mock_resp.is_redirect = False
            mock_resp.status_code = 200

            with patch("requests.get", return_value=mock_resp):
                result = self.runner.invoke(
                    app,
                    [
                        "download",
                        "https://images.example.com/photo.jpg",
                        "-o",
                        tmp_dir,
                        "-n",
                        "safe_photo.jpg",
                    ],
                )
                self.assertEqual(result.exit_code, 0)
                downloaded_file = os.path.join(tmp_dir, "safe_photo.jpg")
                self.assertTrue(os.path.exists(downloaded_file))

            # 2. Disallowed protocol attack attempt (e.g. file:///etc/passwd)
            result_scheme = self.runner.invoke(
                app,
                [
                    "download",
                    "file:///etc/passwd",
                    "-o",
                    tmp_dir,
                    "-n",
                    "passwd.jpg",
                ],
            )
            self.assertNotEqual(result_scheme.exit_code, 0)
            self.assertIn(
                "Disallowed protocol scheme",
                self._combined_output(result_scheme),
            )

    def test_e2e_cli_include_license_opt_in_output(self):
        sample_img = StockImage(
            id="ov-42",
            source="openverse",
            url_page="https://www.flickr.com/photos/example/42",
            url_original="https://live.staticflickr.com/42_b.jpg",
            title="Lake Sunset",
            license="by-nc-nd 2.0",
            license_url="https://creativecommons.org/licenses/by-nc-nd/2.0/",
            attribution='"Lake Sunset" by barnyz is licensed under CC BY-NC-ND 2.0.',
            extra={"license": "by-nc-nd", "provider": "flickr"},
        )

        with patch(
            "stock_fetcher.clients.openverse.OpenverseClient.search",
            return_value=[sample_img],
        ):
            default_csv = self.runner.invoke(
                app, ["search", "openverse", "lake", "-f", "csv"]
            )
            self.assertEqual(default_csv.exit_code, 0)
            self.assertEqual(
                default_csv.stdout.splitlines()[0],
                "id,source,url_page,url_original,title",
            )

            opt_in_csv = self.runner.invoke(
                app,
                ["search", "openverse", "lake", "-f", "csv", "--include-license"],
            )
            self.assertEqual(opt_in_csv.exit_code, 0)
            lines = opt_in_csv.stdout.splitlines()
            self.assertEqual(
                lines[0],
                "id,source,url_page,url_original,title,license,license_url,attribution",
            )
            self.assertIn("by-nc-nd 2.0", lines[1])
            self.assertIn("creativecommons.org/licenses/by-nc-nd/2.0/", lines[1])

            opt_in_table = self.runner.invoke(
                app,
                ["search", "openverse", "lake", "--include-license"],
                terminal_width=200,
            )
            self.assertEqual(opt_in_table.exit_code, 0)
            self.assertIn("License", opt_in_table.stdout)
            self.assertIn("by-nc-nd", opt_in_table.stdout)
            self.assertIn("barnyz", opt_in_table.stdout)

    def test_e2e_mcp_tool_execution(self):
        sample_img = StockImage(
            id="mcp-99",
            source="openverse",
            url_page="https://www.flickr.com/photos/example/99",
            url_original="https://live.staticflickr.com/99_b.jpg",
            title="MCP Tool Lake",
            license="by-nc-nd 2.0",
            license_url="https://creativecommons.org/licenses/by-nc-nd/2.0/",
            attribution='"MCP Tool Lake" by barnyz is licensed under CC BY-NC-ND 2.0.',
            extra={"license": "by-nc-nd", "provider": "flickr"},
        )

        self.assertNotIn("copyright-free", (search_images.__doc__ or "").lower())

        with patch(
            "stock_fetcher.clients.openverse.OpenverseClient.search",
            return_value=[sample_img],
        ):
            res_str = search_images(provider="openverse", term="lake", limit=1, page=1)
            payload = json.loads(res_str)
            self.assertEqual(payload["provider"], "openverse")
            self.assertEqual(payload["term"], "lake")
            self.assertEqual(payload["count"], 1)
            self.assertEqual(payload["results"][0]["id"], "mcp-99")
            self.assertEqual(
                payload["results"][0]["url_original"],
                "https://live.staticflickr.com/99_b.jpg",
            )
            self.assertEqual(payload["results"][0]["license"], "by-nc-nd 2.0")
            self.assertEqual(
                payload["results"][0]["license_url"],
                "https://creativecommons.org/licenses/by-nc-nd/2.0/",
            )
            self.assertIn("CC BY-NC-ND 2.0", payload["results"][0]["attribution"])
            self.assertEqual(payload["results"][0]["extra"]["provider"], "flickr")

        with patch(
            "stock_fetcher.clients.openverse.OpenverseClient.search",
            return_value=[],
        ):
            empty_payload = json.loads(
                search_images(provider="openverse", term="nonexistent", limit=1)
            )
            self.assertEqual(empty_payload["count"], 0)
            self.assertEqual(empty_payload["results"], [])

    def test_mcp_rejects_nul_only_term_and_clamps_limits(self):
        with patch(
            "stock_fetcher.clients.wikimedia.WikimediaClient.search", return_value=[]
        ) as search:
            self.assertEqual(
                search_images(provider="wikimedia", term=" \0 "),
                "Error: Search term cannot be empty.",
            )
            search.assert_not_called()
            for limit, expected in ((-5, 1), (99, 30)):
                with self.subTest(limit=limit):
                    payload = json.loads(
                        search_images(
                            provider=" WiKiMeDiA ",
                            term="  cliff  ",
                            limit=limit,
                            page=7,
                            cursor="p2",
                        )
                    )
                    self.assertEqual(
                        payload,
                        {
                            "provider": "wikimedia",
                            "term": "cliff",
                            "count": 0,
                            "results": [],
                        },
                    )
                    search.assert_called_with(
                        "cliff", limit=expected, page=7, cursor="p2"
                    )


if __name__ == "__main__":
    unittest.main()
