"""Tests for the live PyPI version-availability preflight."""

from __future__ import annotations

import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from check_pypi_version_available import require_version_absent


class Response:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class PyPIVersionAvailabilityTests(unittest.TestCase):
    @patch("check_pypi_version_available.urlopen", return_value=Response())
    def test_rejects_an_existing_version(self, _urlopen):
        with self.assertRaisesRegex(ValueError, "already exists on PyPI"):
            require_version_absent("prefetchguard-core", "1.1.2")

    @patch(
        "check_pypi_version_available.urlopen",
        side_effect=HTTPError("https://pypi.org/", 404, "not found", {}, None),
    )
    def test_accepts_a_missing_version(self, _urlopen):
        require_version_absent("prefetchguard-core", "1.1.2")

    @patch(
        "check_pypi_version_available.urlopen",
        side_effect=HTTPError("https://pypi.org/", 503, "unavailable", {}, None),
    )
    def test_fails_closed_on_registry_server_errors(self, _urlopen):
        with self.assertRaisesRegex(RuntimeError, "HTTP 503"):
            require_version_absent("prefetchguard-policy", "1.1.2")

    @patch(
        "check_pypi_version_available.urlopen",
        side_effect=URLError("temporary DNS failure"),
    )
    def test_fails_closed_on_network_errors(self, _urlopen):
        with self.assertRaisesRegex(RuntimeError, "temporary DNS failure"):
            require_version_absent("prefetchguard-policy", "1.1.2")


if __name__ == "__main__":
    unittest.main()
