import stat
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import Mock, patch

import requests

from stock_fetcher.cli.main import _download_single_image

URL = "https://images.example.test/photo.jpg"


def response(body=(), status=200, headers=None):
    reply = requests.Response()
    reply.url = URL
    reply.status_code = status
    reply.headers.update(headers or {})
    reply.iter_content = Mock(return_value=iter(body))
    reply.close = Mock()
    return reply


class DownloadTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)
        self.target = self.directory / "photo.jpg"
        self.target.write_bytes(b"old image")
        host_patch = patch("stock_fetcher.cli.main._validate_safe_public_host")
        get_patch = patch("requests.get")
        self.validate_host = host_patch.start()
        self.addCleanup(host_patch.stop)
        self.get = get_patch.start()
        self.addCleanup(get_patch.stop)

    def download(self):
        return _download_single_image(URL, str(self.directory))

    def assert_target_preserved(self):
        self.assertEqual(self.target.read_bytes(), b"old image")
        self.assertEqual(list(self.directory.iterdir()), [self.target])

    def test_replacement_is_visible_only_after_stream_finishes_and_response_closes(
        self,
    ):
        def stream():
            yield b"new "
            self.assertEqual(self.target.read_bytes(), b"old image")
            yield b"image"

        reply = response(stream(), headers={"Content-Length": "9"})
        reply.close.side_effect = lambda: self.assertEqual(
            self.target.read_bytes(), b"old image"
        )
        self.get.return_value = reply
        self.assertEqual(Path(self.download()), self.target.resolve())
        self.assertEqual(self.target.read_bytes(), b"new image")
        self.assertEqual(stat.S_IMODE(self.target.stat().st_mode), 0o600)
        self.assertEqual(list(self.directory.iterdir()), [self.target])
        reply.close.assert_called_once_with()

    def test_stream_error_and_keyboard_interrupt_remove_the_temporary_file(self):
        def interrupted(error):
            yield b"incomplete"
            raise error

        for error in (requests.exceptions.ChunkedEncodingError(), KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__):
                reply = response(interrupted(error))
                self.get.return_value = reply
                with self.assertRaises(type(error)):
                    self.download()
                self.assert_target_preserved()
                reply.close.assert_called_once_with()

    def test_failed_first_download_leaves_no_file(self):
        self.target.unlink()
        reply = response((b"short",), headers={"Content-Length": "10"})
        self.get.return_value = reply
        with self.assertRaisesRegex(ValueError, "length"):
            self.download()
        self.assertEqual(list(self.directory.iterdir()), [])
        reply.close.assert_called_once_with()

    def test_rejects_invalid_incomplete_and_oversized_responses(self):
        cases = (
            (response(status=404), requests.HTTPError, "404"),
            (response((b"part",), status=206), ValueError, "partial"),
            (response(), ValueError, "empty"),
            (
                response((b"123",), headers={"Content-Length": "-1"}),
                ValueError,
                "Content-Length",
            ),
            (
                response((b"123",), headers={"Content-Length": "1, 2"}),
                ValueError,
                "Content-Length",
            ),
            (
                response((b"123",), headers={"Content-Length": "4"}),
                ValueError,
                "length",
            ),
            (
                response((b"123",), headers={"Content-Length": "2"}),
                ValueError,
                "length",
            ),
            (
                response((b"12345",), headers={"Content-Length": "5"}),
                ValueError,
                "maximum",
            ),
            (response((b"123", b"45")), ValueError, "exceeded"),
        )
        with patch("stock_fetcher.cli.main.MAX_DOWNLOAD_SIZE_BYTES", 4):
            for reply, exception, pattern in cases:
                with self.subTest(status=reply.status_code, headers=reply.headers):
                    self.get.return_value = reply
                    with self.assertRaisesRegex(exception, pattern):
                        self.download()
                    self.assert_target_preserved()
                    reply.close.assert_called_once_with()

    def test_accepts_compressed_and_absent_content_length_and_exact_byte_limit(self):
        for headers in (
            {"Content-Encoding": "gzip", "Content-Length": "2"},
            {},
            {"Content-Length": "4"},
        ):
            with (
                self.subTest(headers=headers),
                patch("stock_fetcher.cli.main.MAX_DOWNLOAD_SIZE_BYTES", 4),
            ):
                reply = response((b"", b"123", b"4"), headers=headers)
                self.get.return_value = reply
                self.download()
                self.assertEqual(self.target.read_bytes(), b"1234")
                reply.close.assert_called_once_with()

    def test_replace_error_preserves_existing_file_after_closing_response(self):
        reply = response((b"new image",))
        self.get.return_value = reply

        def failed_replace(source, destination):
            self.assertEqual(Path(source).read_bytes(), b"new image")
            self.assertEqual(Path(destination), self.target.resolve())
            reply.close.assert_called_once_with()
            raise PermissionError("cannot replace")

        with patch("stock_fetcher.cli.main.os.replace", side_effect=failed_replace):
            with self.assertRaisesRegex(PermissionError, "cannot replace"):
                self.download()
        self.assert_target_preserved()

    def test_response_close_failure_preserves_existing_file(self):
        reply = response((b"new image",))
        reply.close.side_effect = OSError("failed to close response")
        self.get.return_value = reply
        with self.assertRaisesRegex(OSError, "failed to close response"):
            self.download()
        self.assert_target_preserved()

    def test_redirect_responses_close_and_every_host_is_revalidated(self):
        redirect = response(
            status=302, headers={"Location": "https://cdn.example.test/new.jpg"}
        )
        final = response((b"new image",))

        def request(url, **kwargs):
            self.assertFalse(kwargs["allow_redirects"])
            if url == URL:
                return redirect
            redirect.close.assert_called_once_with()
            self.assertEqual(url, "https://cdn.example.test/new.jpg")
            self.validate_host.assert_called_with("cdn.example.test")
            return final

        self.get.side_effect = request
        self.download()
        self.assertEqual(self.target.read_bytes(), b"new image")
        final.close.assert_called_once_with()

    def test_unusable_redirects_close_without_requesting_the_destination(self):
        for location, reason in (
            (None, "Location"),
            ("https://blocked.example.test/image.jpg", "non-public"),
            ("file:///image.jpg", "protocol scheme"),
        ):
            with self.subTest(location=location):
                redirect = response(
                    status=302, headers={"Location": location} if location else {}
                )
                self.get.reset_mock()
                self.get.return_value = redirect
                self.validate_host.side_effect = [None, ValueError("non-public host")]
                with self.assertRaisesRegex(ValueError, reason):
                    self.download()
                redirect.close.assert_called_once_with()
                self.get.assert_called_once()
                self.assert_target_preserved()

    def test_redirect_budget_closes_every_response(self):
        replies = [
            response(status=302, headers={"Location": "/next.jpg"}) for _ in range(5)
        ]
        self.get.side_effect = replies
        with self.assertRaisesRegex(ValueError, "maximum redirect hops"):
            self.download()
        self.assertEqual(self.get.call_count, 5)
        for reply in replies:
            reply.close.assert_called_once_with()
        self.assert_target_preserved()

    def test_replacing_a_symlink_inside_the_output_directory_leaves_its_target_intact(
        self,
    ):
        original = self.directory / "original.jpg"
        self.target.rename(original)
        self.target.symlink_to(original)
        self.get.return_value = response((b"new image",))
        self.download()
        self.assertFalse(self.target.is_symlink())
        self.assertEqual(self.target.read_bytes(), b"new image")
        self.assertEqual(original.read_bytes(), b"old image")

    def test_destination_outside_output_directory_is_rejected_before_fetching(self):
        with tempfile.TemporaryDirectory() as external:
            original = Path(external) / "original.jpg"
            self.target.rename(original)
            self.target.symlink_to(original)
            with self.assertRaisesRegex(ValueError, "Path traversal"):
                self.download()
            self.get.assert_not_called()
            self.assertEqual(original.read_bytes(), b"old image")

    def test_concurrent_downloads_use_separate_temporary_files(self):
        ready = Barrier(3, timeout=5)
        finish = Barrier(3, timeout=5)

        def stream(body):
            yield body[:4]
            ready.wait()
            finish.wait()
            yield body[4:]

        first, second = b"first complete", b"second complete"
        self.get.side_effect = [response(stream(first)), response(stream(second))]
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(self.download) for _ in range(2)]
            ready.wait()
            try:
                self.assertEqual(self.target.read_bytes(), b"old image")
                self.assertEqual(len(list(self.directory.glob("*.part"))), 2)
            finally:
                finish.wait()
            for job in jobs:
                self.assertEqual(Path(job.result()), self.target.resolve())
        self.assertIn(self.target.read_bytes(), (first, second))
        self.assertEqual(list(self.directory.iterdir()), [self.target])
