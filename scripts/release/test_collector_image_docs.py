"""Keep Collector image documentation tied to verified release artifacts."""

from __future__ import annotations

import unittest
from pathlib import Path


IMAGE_DOC = (
    Path(__file__).resolve().parents[2] / "services" / "collector" / "IMAGE.md"
)


class CollectorImageDocumentationTests(unittest.TestCase):
    def test_release_manifest_and_digest_are_required(self):
        text = IMAGE_DOC.read_text(encoding="utf-8")
        self.assertIn("collector-image.json", text)
        self.assertIn("@sha256:REPLACE_WITH_VERIFIED_DIGEST", text)
        self.assertIn("source revision", text.lower())
        self.assertIn("attestations", text.lower())

    def test_unverified_v1_release_is_not_advertised_as_a_pullable_image(self):
        text = IMAGE_DOC.read_text(encoding="utf-8")
        self.assertIn("does **not** contain a `collector-image.json` asset", text)
        unverified_image = "ghcr.io/mojtaba-arvin/prefetchguard/collector:1.0.0"
        self.assertNotIn(f"export PREFETCHGUARD_COLLECTOR_IMAGE={unverified_image}", text)
        self.assertNotIn(f"docker pull {unverified_image}", text)
        self.assertIn("issue #321", text.lower())


if __name__ == "__main__":
    unittest.main()
