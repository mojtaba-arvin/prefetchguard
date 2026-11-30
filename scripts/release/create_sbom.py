"""Create a CycloneDX inventory SBOM for exact staged distribution artifacts."""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def _purl(kind: str, name: str, version: str) -> str:
    if kind == "python-wheel":
        normalized = re.sub(r"[-_.]+", "-", name).lower()
        return f"pkg:pypi/{quote(normalized, safe='.-')}@{quote(version, safe='.-')}"
    if kind == "npm-tarball":
        return f"pkg:npm/{quote(name, safe='/.-')}@{quote(version, safe='.-')}"
    raise ValueError(f"unsupported release artifact kind: {kind}")


def generate_sbom(
    artifact_root: Path,
    manifest: dict,
    *,
    package_version: str,
    contract_version: str,
) -> dict:
    from scripts.offline.bundle_manifest import verify_manifest

    errors = verify_manifest(artifact_root, manifest)
    if errors:
        raise ValueError(f"offline artifact manifest failed verification: {errors}")
    components = []
    for item in manifest.get("artifacts", []):
        name = item.get("name")
        version = item.get("version")
        license_name = item.get("license")
        digest = item.get("sha256")
        kind = item.get("kind")
        relative = item.get("path")
        if not all(
            isinstance(value, str) and value
            for value in (name, version, license_name, digest, kind, relative)
        ):
            raise ValueError("artifact manifest entries must contain complete package metadata")
        purl = _purl(kind, name, version)
        license_entry = (
            {"license": {"id": license_name}}
            if re.fullmatch(r"[A-Za-z0-9.+-]+", license_name)
            else {"license": {"name": license_name}}
        )
        components.append(
            {
                "type": "library",
                "bom-ref": f"urn:prefetchguard:artifact:{digest}",
                "name": name,
                "version": version,
                "licenses": [license_entry],
                "purl": purl,
                "hashes": [{"alg": "SHA-256", "content": digest}],
                "properties": [
                    {"name": "prefetchguard:artifact:path", "value": relative},
                    {"name": "prefetchguard:artifact:kind", "value": kind},
                    {
                        "name": "prefetchguard:artifact:sizeBytes",
                        "value": str(item["sizeBytes"]),
                    },
                ],
            }
        )
    if not components:
        raise ValueError("release SBOM must contain at least one distribution component")
    source_commit = manifest.get("sourceCommit")
    if not isinstance(source_commit, str) or not source_commit:
        raise ValueError("artifact manifest must identify its source commit")
    serial_seed = json.dumps(
        {"sourceCommit": source_commit, "components": components},
        sort_keys=True,
        separators=(",", ":"),
    )
    serial = uuid.uuid5(uuid.NAMESPACE_URL, f"prefetchguard:{serial_seed}")
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{serial}",
        "version": 1,
        "metadata": {
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "component": {
                "type": "application",
                "name": "prefetchguard-offline-distribution",
                "version": package_version,
            },
            "properties": [
                {"name": "prefetchguard:sourceCommit", "value": source_commit},
                {"name": "prefetchguard:contractVersion", "value": contract_version},
                {
                    "name": "prefetchguard:sbomScope",
                    "value": "staged distribution artifact inventory",
                },
            ],
        },
        "components": components,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--package-version", required=True)
    parser.add_argument("--contract-version", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        sbom = generate_sbom(
            args.root,
            manifest,
            package_version=args.package_version,
            contract_version=args.contract_version,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(sbom, sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
        )
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({"components": len(sbom["components"]), "output": str(args.output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
