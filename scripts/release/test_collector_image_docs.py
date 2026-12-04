"""Keep the documented standalone Collector install pinned and hardened."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMAGE_DOC = ROOT / "services/collector/IMAGE.md"


def test_release_manifest_and_digest_are_required():
    text = IMAGE_DOC.read_text(encoding="utf-8")
    assert "collector-image.json" in text
    assert "sha256:2571c99288c37384e62db571632fc868714a5f3e984e496015dd9e8770db5190" in text
    assert "be0c545658c81abd0da5965e35df85921edd940f" in text
    assert "BuildKit SBOM and provenance attestations" in text


def test_standalone_install_is_docker_only_and_hardened():
    text = IMAGE_DOC.read_text(encoding="utf-8")
    for required in (
        "Docker CLI only",
        "docker pull",
        "--env-file",
        "--publish 127.0.0.1:8000:8000",
        "--mount type=volume,source=prefetchguard-collector-data,target=/data",
        "--read-only",
        "--cap-drop ALL",
        "--security-opt no-new-privileges:true",
        "--health-cmd",
        "docker volume rm prefetchguard-collector-data",
        "source.backup(target)",
        "docker cp prefetchguard-collector:/data/collector-backup.sqlite3",
        "docker login ghcr.io",
        "test_published_collector_install.sh",
    ):
        assert required in text


def test_legacy_unverified_v1_image_is_not_recommended():
    text = IMAGE_DOC.read_text(encoding="utf-8")
    unverified_image = "ghcr.io/mojtaba-arvin/prefetchguard/collector:1.0.0"
    assert unverified_image not in text
    assert "anonymous pull" in text
    assert "fixed `local` tenant" in text
