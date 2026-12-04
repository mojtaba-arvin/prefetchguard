"""Keep Collector image documentation tied to verified release artifacts."""

IMAGE_DOC = (
    __file__.split("/scripts/release/", 1)[0]
    + "/services/collector/IMAGE.md"
)


def test_release_manifest_and_digest_are_required():
    with open(IMAGE_DOC, encoding="utf-8") as source:
        text = source.read()
    assert "collector-image.json" in text
    assert "@sha256:REPLACE_WITH_VERIFIED_DIGEST" in text
    assert "source revision" in text.lower()
    assert "attestations" in text.lower()


def test_unverified_v1_release_is_not_advertised_as_a_pullable_image():
    with open(IMAGE_DOC, encoding="utf-8") as source:
        text = source.read()
    assert "does **not** contain a `collector-image.json` asset" in text
    unverified_image = "ghcr.io/mojtaba-arvin/prefetchguard/collector:1.0.0"
    assert f"export PREFETCHGUARD_COLLECTOR_IMAGE={unverified_image}" not in text
    assert f"docker pull {unverified_image}" not in text
    assert "issue #321" in text.lower()
