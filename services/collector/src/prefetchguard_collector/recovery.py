"""Offline two-person break-glass approval verification and replay protection."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_NONCE = re.compile(r"^[0-9a-f]{64}$")
_MAX_APPROVAL_SECONDS = 300
_CLOCK_SKEW_SECONDS = 30


@dataclass(frozen=True)
class VerifiedRecoveryApproval:
    """Validated, threshold-signed recovery request; contains no private keys."""

    payload: dict[str, str]
    approver_key_ids: tuple[str, ...]
    allowed_admin_roles: frozenset[str]


def _read_owner_only_json(path: str | Path) -> dict[str, Any]:
    target = Path(path).expanduser()
    if target.is_symlink():
        raise PermissionError("recovery input must not be a symlink")
    descriptor = os.open(
        target, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    )
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            raise PermissionError("recovery input must be a regular file")
        if os.name == "posix":
            if metadata.st_uid != os.getuid():
                raise PermissionError(
                    "recovery input must be owned by the current user"
                )
            if stat.S_IMODE(metadata.st_mode) & 0o077:
                raise PermissionError("recovery input permissions must be 0600")
        with os.fdopen(descriptor, "r", encoding="utf-8") as stream:
            descriptor = -1
            raw = stream.read(16_385)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
    if len(raw) > 16_384:
        raise ValueError("recovery input exceeds 16 KiB")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("recovery input must be a JSON object")
    return value


def canonical_payload(payload: dict[str, str]) -> bytes:
    """Return the exact UTF-8 bytes that approvers must sign."""
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def _parse_timestamp(value: str, field: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an offset-aware timestamp")
    parsed_value = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(parsed_value)
    except ValueError as exc:
        raise ValueError(f"{field} must be an offset-aware timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include a timezone offset")
    return parsed.astimezone(timezone.utc)


def verify_recovery_approval(
    approval_path: str | Path,
    trusted_keys_path: str | Path,
    *,
    now: datetime | None = None,
) -> VerifiedRecoveryApproval:
    """Verify an expiring Ed25519 approval against an owner-only trust file."""
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PublicKey,
        )
    except ImportError as exc:
        raise RuntimeError(
            "install the recovery extra with pip install "
            "'prefetchguard-collector[recovery]'"
        ) from exc

    trust = _read_owner_only_json(trusted_keys_path)
    if set(trust) != {"version", "requiredApprovals", "allowedAdminRoles", "keys"}:
        raise ValueError("invalid trusted recovery key document")
    if trust["version"] != "1.0.0":
        raise ValueError("unsupported trusted recovery key document version")
    required = trust["requiredApprovals"]
    roles = trust["allowedAdminRoles"]
    keys = trust["keys"]
    if (
        type(required) is not int
        or required < 2
        or not isinstance(roles, list)
        or not roles
        or any(
            not isinstance(role, str) or not _IDENTIFIER.fullmatch(role)
            for role in roles
        )
        or len(roles) != len(set(roles))
        or not isinstance(keys, list)
    ):
        raise ValueError("invalid trusted recovery policy")
    trusted: dict[str, bytes] = {}
    for item in keys:
        if not isinstance(item, dict) or set(item) != {"keyId", "publicKey"}:
            raise ValueError("invalid trusted recovery key entry")
        key_id = item["keyId"]
        if not isinstance(key_id, str) or not _IDENTIFIER.fullmatch(key_id):
            raise ValueError("invalid recovery key ID")
        try:
            public_key = base64.b64decode(item["publicKey"], validate=True)
        except (ValueError, TypeError) as exc:
            raise ValueError("invalid recovery public key encoding") from exc
        if len(public_key) != 32 or key_id in trusted:
            raise ValueError("duplicate key ID or invalid Ed25519 public key")
        trusted[key_id] = public_key
    if required > len(trusted):
        raise ValueError("approval threshold exceeds the trusted key count")

    approval = _read_owner_only_json(approval_path)
    if set(approval) != {"version", "payload", "signatures"}:
        raise ValueError("invalid recovery approval envelope")
    if approval["version"] != "1.0.0":
        raise ValueError("unsupported recovery approval version")
    payload = approval["payload"]
    signatures = approval["signatures"]
    required_fields = {
        "nonce",
        "issuedAt",
        "expiresAt",
        "issuer",
        "subject",
        "tenantId",
        "role",
        "incidentId",
    }
    if (
        not isinstance(payload, dict)
        or set(payload) != required_fields
        or not isinstance(signatures, list)
        or not isinstance(payload.get("nonce"), str)
        or not _NONCE.fullmatch(payload["nonce"])
        or not isinstance(payload.get("subject"), str)
        or not payload["subject"]
        or not isinstance(payload.get("tenantId"), str)
        or not _IDENTIFIER.fullmatch(payload["tenantId"])
        or not isinstance(payload.get("role"), str)
        or payload["role"] not in roles
        or not isinstance(payload.get("incidentId"), str)
        or not _IDENTIFIER.fullmatch(payload["incidentId"])
    ):
        raise ValueError("invalid recovery approval payload")
    issuer = payload["issuer"]
    if not isinstance(issuer, str) or not issuer.startswith("https://"):
        raise ValueError("recovery issuer must use HTTPS")

    issued_at = _parse_timestamp(payload["issuedAt"], "issuedAt")
    expires_at = _parse_timestamp(payload["expiresAt"], "expiresAt")
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("verification clock must be timezone-aware")
    current = current.astimezone(timezone.utc)
    if issued_at > current + timedelta(seconds=_CLOCK_SKEW_SECONDS):
        raise PermissionError("recovery approval is not yet valid")
    if expires_at <= current:
        raise PermissionError("recovery approval has expired")
    if expires_at <= issued_at or expires_at - issued_at > timedelta(
        seconds=_MAX_APPROVAL_SECONDS
    ):
        raise ValueError("recovery approval validity must not exceed five minutes")

    signed_bytes = canonical_payload(payload)
    seen: set[str] = set()
    verified: list[str] = []
    for item in signatures:
        if not isinstance(item, dict) or set(item) != {"keyId", "signature"}:
            raise ValueError("invalid recovery signature entry")
        key_id = item["keyId"]
        if not isinstance(key_id, str) or key_id not in trusted or key_id in seen:
            raise PermissionError("untrusted or duplicate recovery approver")
        seen.add(key_id)
        try:
            signature = base64.b64decode(item["signature"], validate=True)
            Ed25519PublicKey.from_public_bytes(trusted[key_id]).verify(
                signature, signed_bytes
            )
        except (ValueError, TypeError) as exc:
            raise PermissionError("invalid recovery approval signature") from exc
        except Exception as exc:
            # InvalidSignature is deliberately normalized without exposing key details.
            raise PermissionError("invalid recovery approval signature") from exc
        verified.append(key_id)
    if len(verified) < required:
        raise PermissionError("recovery approval threshold was not met")

    return VerifiedRecoveryApproval(
        payload=dict(payload),
        approver_key_ids=tuple(sorted(verified)),
        allowed_admin_roles=frozenset(roles),
    )


def consume_recovery_nonce(ledger_directory: str | Path, nonce: str) -> None:
    """Atomically consume an approval nonce in a separate durable marker directory."""
    directory = Path(ledger_directory).expanduser()
    if directory.is_symlink() or not directory.is_dir():
        raise PermissionError("recovery replay ledger must be an existing directory")
    if os.name == "posix":
        metadata = directory.stat()
        if metadata.st_uid != os.getuid() or stat.S_IMODE(metadata.st_mode) & 0o077:
            raise PermissionError("recovery replay ledger must be owner-only (0700)")
    if not isinstance(nonce, str) or not _NONCE.fullmatch(nonce):
        raise ValueError("invalid recovery nonce")
    marker = directory / (hashlib.sha256(nonce.encode("ascii")).hexdigest() + ".used")
    descriptor = os.open(
        marker,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
        0o600,
    )
    try:
        consumed_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        with os.fdopen(descriptor, "w", encoding="ascii") as stream:
            descriptor = -1
            stream.write(consumed_at + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        directory_fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
