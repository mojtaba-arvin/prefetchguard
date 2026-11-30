"""Create and verify an integrity manifest for a staged offline bundle."""

from __future__ import annotations

import argparse
import hashlib
import json
import tarfile
from email.parser import Parser
from pathlib import Path, PurePosixPath
from typing import Any
from zipfile import ZipFile

MANIFEST_VERSION = "1.0.0"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def artifact_metadata(path: Path) -> dict[str, str]:
    name = path.name
    version = "unknown"
    license_name = "unknown"
    kind = "file"
    if path.suffix == ".whl":
        kind = "python-wheel"
        with ZipFile(path) as archive:
            metadata_files = [
                item for item in archive.namelist() if item.endswith(".dist-info/METADATA")
            ]
            if len(metadata_files) != 1:
                raise ValueError(f"wheel must contain exactly one METADATA: {name}")
            metadata = Parser().parsestr(archive.read(metadata_files[0]).decode("utf-8"))
            name = metadata.get("Name", name)
            version = metadata.get("Version", "unknown")
            license_name = (
                metadata.get("License-Expression") or metadata.get("License") or "unknown"
            )
    elif path.name.endswith(".tgz"):
        kind = "npm-tarball"
        with tarfile.open(path, "r:gz") as archive:
            members = [item for item in archive.getmembers() if item.name == "package/package.json"]
            if len(members) != 1:
                raise ValueError(f"npm tarball must contain package/package.json: {path.name}")
            handle = archive.extractfile(members[0])
            if handle is None:
                raise ValueError(f"cannot read npm package metadata: {path.name}")
            metadata = json.loads(handle.read())
            name = metadata.get("name", name)
            version = metadata.get("version", "unknown")
            license_value = metadata.get("license", "unknown")
            license_name = (
                license_value
                if isinstance(license_value, str)
                else json.dumps(license_value, sort_keys=True)
            )
    return {"name": str(name), "version": str(version), "license": str(license_name), "kind": kind}


def create_manifest(
    artifact_root: Path,
    *,
    source_commit: str,
    runtimes: dict[str, str],
) -> dict[str, Any]:
    if not artifact_root.is_dir():
        raise ValueError("artifact root must be a directory")
    artifacts = []
    for path in sorted(artifact_root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"symlinks are not allowed in offline bundles: {path}")
        if not path.is_file() or path.name == "manifest.json":
            continue
        relative = path.relative_to(artifact_root).as_posix()
        metadata = artifact_metadata(path)
        artifacts.append(
            {
                "path": relative,
                "sizeBytes": path.stat().st_size,
                "sha256": sha256_file(path),
                **metadata,
            }
        )
    if not artifacts:
        raise ValueError("offline bundle must contain at least one staged artifact")
    if any(item["license"] == "unknown" for item in artifacts):
        raise ValueError("every staged wheel/npm tarball must expose license metadata")
    return {
        "manifestVersion": MANIFEST_VERSION,
        "sourceCommit": source_commit,
        "runtimes": runtimes,
        "artifactCount": len(artifacts),
        "artifacts": artifacts,
    }


def verify_manifest(artifact_root: Path, manifest: dict[str, Any]) -> list[str]:
    errors = []
    if not isinstance(manifest, dict) or manifest.get("manifestVersion") != MANIFEST_VERSION:
        return ["unsupported_manifest"]
    artifacts = manifest.get("artifacts")
    artifact_count = manifest.get("artifactCount")
    if (
        not isinstance(artifacts, list)
        or isinstance(artifact_count, bool)
        or not isinstance(artifact_count, int)
        or artifact_count != len(artifacts)
    ):
        return ["invalid_artifact_list"]
    seen = set()
    for item in artifacts:
        if not isinstance(item, dict):
            errors.append("invalid_artifact_entry")
            continue
        relative = item.get("path")
        if not isinstance(relative, str):
            errors.append("invalid_artifact_path")
            continue
        parsed = PurePosixPath(relative)
        if parsed.is_absolute() or ".." in parsed.parts or relative in seen:
            errors.append(f"unsafe_or_duplicate_path:{relative}")
            continue
        seen.add(relative)
        path = artifact_root
        has_symlink_parent = False
        for part in parsed.parts:
            path = path / part
            if path.is_symlink():
                has_symlink_parent = True
                break
        if has_symlink_parent or not path.is_file():
            errors.append(f"artifact_missing_or_symlink:{relative}")
            continue
        size = item.get("sizeBytes")
        digest = item.get("sha256")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            errors.append(f"invalid_size:{relative}")
            continue
        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or any(character not in "0123456789abcdef" for character in digest)
        ):
            errors.append(f"invalid_sha256:{relative}")
            continue
        if path.stat().st_size != size:
            errors.append(f"size_mismatch:{relative}")
        if sha256_file(path) != digest:
            errors.append(f"sha256_mismatch:{relative}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create")
    create.add_argument("--root", type=Path, required=True)
    create.add_argument("--source-commit", required=True)
    create.add_argument("--python-version", required=True)
    create.add_argument("--node-version", required=True)
    create.add_argument("--output", type=Path, required=True)
    verify = commands.add_parser("verify")
    verify.add_argument("--root", type=Path, required=True)
    verify.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "create":
            manifest = create_manifest(
                args.root,
                source_commit=args.source_commit,
                runtimes={"python": args.python_version, "node": args.node_version},
            )
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8"
            )
            print(
                json.dumps(
                    {"artifactCount": manifest["artifactCount"], "manifest": str(args.output)}
                )
            )
            return 0
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        errors = verify_manifest(args.root, manifest)
        print(json.dumps({"valid": not errors, "errors": errors}, sort_keys=True))
        return 0 if not errors else 1
    except (OSError, ValueError, json.JSONDecodeError, tarfile.TarError) as exc:
        parser.error(str(exc))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
