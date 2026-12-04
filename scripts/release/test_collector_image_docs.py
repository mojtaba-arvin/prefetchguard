"""Keep Collector image documentation tied to verified release artifacts."""

from __future__ import annotations

import os
import unittest


IMAGE_DOC = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "services", "collector", "IMAGE.md")
)


class CollectorImageDocumentationTests(unittest.TestCase):
    def test_release_manifest_and_digest_are_required(self):
        with open(IMAGE_DOC, encoding="utf-8") as source:
            text = source.read()
        self.assertIn("collector-image.json", text)
        self.assertIn("@sha256:REPLACE_WITH_VERIFIED_DIGEST", text)
        self.assertIn("source revision", text.lower())
        self.assertIn("attestations", text.lower())

    def test_unverified_v1_release_is_not_advertised_as_a_pullable_image(self):
        with open(IMAGE_DOC, encoding="utf-8") as source:
            text = source.read()
        self.assertIn("does **not** contain a `collector-image.json` asset", text)
        unverified_image = "ghcr.io/mojtaba-arvin/prefetchguard/collector:1.0.0"
        self.assertNotIn(f"export PREFETCHGUARD_COLLECTOR_IMAGE={unverified_image}", text)
        self.assertNotIn(f"docker pull {unverified_image}", text)
        self.assertIn("issue #321", text.lower())


if __name__ == "__main__":
    unittest.main()
