"""Tamper-evident OSS audit export and verified local retention."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import sqlite3
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Protocol

from .schemas import DECISION_VALIDATOR, PROVENANCE_VALIDATOR

AUDIT_VERSION = "1.0.0"
_ZERO_HASH = "0" * 64
_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


class AuditError(RuntimeError):
    """Base error for audit export and retention operations."""


class AuditVerificationError(AuditError):
    """Raised when an export cannot be verified."""


@dataclass(frozen=True)
class AuditRecord:
    record_type: Literal["decision", "provenance"]
    record_id: str
    record: Mapping[str, Any]

    def __post_init__(self) -> None:
        if not isinstance(self.record_type, str) or self.record_type not in {
            "decision",
            "provenance",
        }:
            raise AuditError("record_type must be decision or provenance")
        if not isinstance(self.record_id, str) or not _IDENTIFIER.fullmatch(self.record_id):
            raise AuditError("record_id must be a bounded opaque identifier")
        _validate_record(self.record_type, self.record)


class RetentionStore(Protocol):
    def list_before(self, cutoff: str, limit: int) -> list[AuditRecord]: ...
    def delete_ids(self, record_ids: Sequence[str]) -> int: ...


def _canonical(value: Any) -> bytes:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise AuditError("audit data must be finite JSON-compatible values") from exc


def _hash(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _validate_record(record_type: str, record: Mapping[str, Any]) -> None:
    if not isinstance(record, Mapping):
        raise AuditError("audit record must be an object")
    validator = DECISION_VALIDATOR if record_type == "decision" else PROVENANCE_VALIDATOR
    errors = list(validator.iter_errors(record))
    if errors:
        path = ".".join(str(part) for part in errors[0].absolute_path)
        raise AuditError(
            f"{record_type} record does not match canonical schema at {path or '<root>'}"
        )


def _parse_timestamp(value: str, field: str) -> datetime:
    if not isinstance(value, str):
        raise AuditError(f"{field} must be an RFC 3339 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AuditError(f"{field} must be an RFC 3339 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise AuditError(f"{field} must include a timezone")
    return parsed


def _iso(clock: Callable[[], datetime]) -> str:
    value = clock()
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise AuditError("clock must return a timezone-aware datetime")
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def export_jsonl(
    records: Iterable[AuditRecord],
    *,
    clock: Callable[[], datetime] | None = None,
    signer: Callable[[bytes], bytes] | None = None,
    key_id: str | None = None,
    max_records: int = 100_000,
) -> tuple[str, dict[str, Any]]:
    """Create a hash-chained JSONL export and a count/final-hash manifest."""
    if isinstance(max_records, bool) or not isinstance(max_records, int) or max_records < 1:
        raise AuditError("max_records must be a positive integer")
    if signer is not None and (not isinstance(key_id, str) or not _IDENTIFIER.fullmatch(key_id)):
        raise AuditError("a bounded key_id is required when signing a manifest")
    lines = []
    previous_hash = _ZERO_HASH
    first_hash = _ZERO_HASH
    record_ids = set()
    for sequence, item in enumerate(records, start=1):
        if sequence > max_records:
            raise AuditError("max_records bound exceeded")
        if not isinstance(item, AuditRecord):
            raise AuditError("records must contain AuditRecord values")
        unique_key = (item.record_type, item.record_id)
        if unique_key in record_ids:
            raise AuditError("duplicate record ID in audit export")
        record_ids.add(unique_key)
        _validate_record(item.record_type, item.record)
        payload = {
            "auditVersion": AUDIT_VERSION,
            "sequence": sequence,
            "previousHash": previous_hash,
            "recordType": item.record_type,
            "recordId": item.record_id,
            "record": dict(item.record),
        }
        entry_hash = _hash(payload)
        entry = {**payload, "entryHash": entry_hash}
        lines.append(_canonical(entry).decode("utf-8"))
        if sequence == 1:
            first_hash = entry_hash
        previous_hash = entry_hash

    manifest_core = {
        "auditVersion": AUDIT_VERSION,
        "entryCount": len(lines),
        "firstHash": first_hash,
        "finalHash": previous_hash,
        "createdAt": _iso(clock or (lambda: datetime.now(timezone.utc))),
    }
    if signer is not None:
        manifest_core["keyId"] = key_id
    manifest_hash = _hash(manifest_core)
    manifest = {**manifest_core, "manifestHash": manifest_hash}
    if signer is not None:
        signature = signer(bytes.fromhex(manifest_hash))
        if not isinstance(signature, bytes) or not signature:
            raise AuditError("signer must return non-empty signature bytes")
        manifest["signature"] = base64.b64encode(signature).decode("ascii")
    return ("\n".join(lines) + ("\n" if lines else "")), manifest


def verify_jsonl(
    jsonl: str,
    manifest: Mapping[str, Any],
    *,
    verifier: Callable[[bytes, bytes, str], bool] | None = None,
    require_signature: bool = False,
    max_records: int = 100_000,
) -> dict[str, Any]:
    """Verify every entry, chain order, manifest count/final hash and optional signature."""
    errors: list[str] = []
    if not isinstance(jsonl, str) or not isinstance(manifest, Mapping):
        return {"valid": False, "errors": ["invalid_export_input"], "entryCount": 0}
    lines = jsonl.splitlines()
    if len(lines) > max_records:
        return {"valid": False, "errors": ["max_records_exceeded"], "entryCount": len(lines)}
    previous_hash = _ZERO_HASH
    first_hash = _ZERO_HASH
    seen_hashes = set()
    seen_ids = set()
    for expected_sequence, line in enumerate(lines, start=1):
        try:
            entry = json.loads(line)
        except (json.JSONDecodeError, TypeError):
            errors.append(f"invalid_json_line:{expected_sequence}")
            continue
        required = {
            "auditVersion",
            "sequence",
            "previousHash",
            "recordType",
            "recordId",
            "record",
            "entryHash",
        }
        if not isinstance(entry, dict) or set(entry) != required:
            errors.append(f"invalid_entry_shape:{expected_sequence}")
            continue
        if entry["auditVersion"] != AUDIT_VERSION:
            errors.append(f"unsupported_audit_version:{expected_sequence}")
        if isinstance(entry["sequence"], bool) or entry["sequence"] != expected_sequence:
            errors.append(f"sequence_mismatch:{expected_sequence}")
        if entry["previousHash"] != previous_hash:
            errors.append(f"chain_link_mismatch:{expected_sequence}")
        entry_hash = entry["entryHash"]
        if not isinstance(entry_hash, str) or not re.fullmatch(r"[a-f0-9]{64}", entry_hash):
            errors.append(f"invalid_entry_hash:{expected_sequence}")
            continue
        payload = {key: value for key, value in entry.items() if key != "entryHash"}
        calculated = _hash(payload)
        if calculated != entry_hash:
            errors.append(f"entry_hash_mismatch:{expected_sequence}")
        if entry_hash in seen_hashes:
            errors.append(f"duplicate_entry_hash:{expected_sequence}")
        seen_hashes.add(entry_hash)
        record_type = entry["recordType"]
        record_id = entry["recordId"]
        if record_type not in {"decision", "provenance"}:
            errors.append(f"invalid_record_type:{expected_sequence}")
        elif not isinstance(record_id, str) or not _IDENTIFIER.fullmatch(record_id):
            errors.append(f"invalid_record_id:{expected_sequence}")
        else:
            unique_key = (record_type, record_id)
            if unique_key in seen_ids:
                errors.append(f"duplicate_record_id:{expected_sequence}")
            seen_ids.add(unique_key)
            try:
                _validate_record(record_type, entry["record"])
            except AuditError:
                errors.append(f"record_schema_invalid:{expected_sequence}")
        if expected_sequence == 1:
            first_hash = entry_hash
        previous_hash = entry_hash

    manifest_fields = {"auditVersion", "entryCount", "firstHash", "finalHash", "createdAt"}
    allowed_manifest_fields = manifest_fields | {"manifestHash", "keyId", "signature"}
    if set(manifest) - allowed_manifest_fields:
        errors.append("unsupported_manifest_fields")
    manifest_core = {key: manifest.get(key) for key in manifest_fields}
    if "keyId" in manifest:
        manifest_core["keyId"] = manifest.get("keyId")
    if manifest.get("auditVersion") != AUDIT_VERSION:
        errors.append("unsupported_manifest_version")
    entry_count = manifest.get("entryCount")
    if isinstance(entry_count, bool) or not isinstance(entry_count, int) or entry_count < 0:
        errors.append("invalid_manifest_entry_count")
    elif entry_count != len(lines):
        errors.append("manifest_entry_count_mismatch")
    if manifest.get("firstHash") != first_hash:
        errors.append("manifest_first_hash_mismatch")
    if manifest.get("finalHash") != previous_hash:
        errors.append("manifest_final_hash_mismatch")
    try:
        _parse_timestamp(manifest.get("createdAt"), "manifest createdAt")
    except AuditError:
        errors.append("invalid_manifest_created_at")
    if manifest.get("manifestHash") != _hash(manifest_core):
        errors.append("manifest_hash_mismatch")

    signature_verified: bool | None = None
    signature = manifest.get("signature")
    if signature is None and "keyId" in manifest:
        errors.append("key_id_without_signature")
    if signature is not None:
        if not isinstance(signature, str) or not isinstance(manifest.get("keyId"), str):
            errors.append("invalid_signature_metadata")
        elif not _IDENTIFIER.fullmatch(manifest["keyId"]):
            errors.append("invalid_signature_metadata")
        elif verifier is None:
            signature_verified = None
            if require_signature:
                errors.append("signature_verifier_required")
        else:
            try:
                signature_bytes = base64.b64decode(signature, validate=True)
                signature_verified = bool(
                    verifier(
                        bytes.fromhex(str(manifest.get("manifestHash", ""))),
                        signature_bytes,
                        manifest["keyId"],
                    )
                )
                if not signature_verified:
                    errors.append("signature_invalid")
            except (ValueError, TypeError):
                errors.append("signature_invalid")
    elif require_signature:
        errors.append("signature_required")

    return {
        "valid": not errors,
        "errors": errors,
        "entryCount": len(lines),
        "finalHash": previous_hash,
        "signatureVerified": signature_verified,
    }


def import_jsonl(
    jsonl: str,
    manifest: Mapping[str, Any],
    *,
    verifier: Callable[[bytes, bytes, str], bool] | None = None,
    require_signature: bool = False,
) -> list[AuditRecord]:
    """Import only after the complete chain and manifest have verified."""
    result = verify_jsonl(
        jsonl,
        manifest,
        verifier=verifier,
        require_signature=require_signature,
    )
    if not result["valid"]:
        raise AuditVerificationError(
            "audit export verification failed: " + ",".join(result["errors"])
        )
    records = []
    for line in jsonl.splitlines():
        entry = json.loads(line)
        records.append(AuditRecord(entry["recordType"], entry["recordId"], entry["record"]))
    return records


def _atomic_write(path: Path, content: str, *, overwrite: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not overwrite:
        raise AuditError(f"refusing to overwrite existing export path: {path.name}")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def export_before_delete(
    store: RetentionStore,
    *,
    cutoff: str,
    jsonl_path: str | Path,
    manifest_path: str | Path,
    limit: int = 10_000,
    clock: Callable[[], datetime] | None = None,
    signer: Callable[[bytes], bytes] | None = None,
    verifier: Callable[[bytes, bytes, str], bool] | None = None,
    key_id: str | None = None,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Export, verify on disk, then delete exactly the exported IDs."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100_000:
        raise AuditError("limit must be between 1 and 100000")
    _parse_timestamp(cutoff, "cutoff")
    if signer is not None and verifier is None:
        raise AuditError("a verifier is required to verify a signed export before deletion")
    jsonl_target = Path(jsonl_path)
    manifest_target = Path(manifest_path)
    if jsonl_target.resolve() == manifest_target.resolve():
        raise AuditError("JSONL and manifest paths must be different")
    if not overwrite and (jsonl_target.exists() or manifest_target.exists()):
        raise AuditError("refusing to overwrite an existing export or manifest")
    records = store.list_before(cutoff, limit)
    if len(records) > limit:
        raise AuditError("retention store returned more records than the requested bound")
    jsonl, manifest = export_jsonl(
        records,
        clock=clock,
        signer=signer,
        key_id=key_id,
        max_records=limit,
    )
    manifest_text = (
        json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    )
    _atomic_write(jsonl_target, jsonl, overwrite=overwrite)
    _atomic_write(manifest_target, manifest_text, overwrite=overwrite)

    stored_jsonl = jsonl_target.read_text(encoding="utf-8")
    stored_manifest = json.loads(manifest_target.read_text(encoding="utf-8"))
    verification = verify_jsonl(
        stored_jsonl,
        stored_manifest,
        verifier=verifier,
        require_signature=signer is not None,
        max_records=limit,
    )
    if not verification["valid"]:
        raise AuditVerificationError(
            "written export failed verification: " + ",".join(verification["errors"])
        )

    record_ids = [record.record_id for record in records]
    deleted = store.delete_ids(record_ids)
    if deleted != len(record_ids):
        raise AuditError(
            f"export verified but only {deleted} of {len(record_ids)} records were deleted"
        )
    return {
        "exported": len(records),
        "deleted": deleted,
        "jsonlPath": str(jsonl_target),
        "manifestPath": str(manifest_target),
        "manifestHash": manifest["manifestHash"],
        "verification": verification,
    }


class SQLiteEventRetentionStore:
    """Retention adapter for the collector's local SQLite events table."""

    def __init__(self, database_path: str) -> None:
        self.connection = sqlite3.connect(database_path, timeout=5.0)
        self.connection.execute("PRAGMA busy_timeout = 5000")
        try:
            self.connection.execute("SELECT event_id, occurred_at, payload FROM events LIMIT 0")
        except sqlite3.Error as exc:
            self.connection.close()
            raise AuditError("database does not contain the collector events table") from exc

    def list_before(self, cutoff: str, limit: int) -> list[AuditRecord]:
        rows = self.connection.execute(
            """
            SELECT event_id, payload FROM events
            WHERE julianday(occurred_at) < julianday(?)
            ORDER BY julianday(occurred_at), event_id
            LIMIT ?
            """,
            (cutoff, limit),
        ).fetchall()
        return [
            AuditRecord("decision", event_id, json.loads(payload)) for event_id, payload in rows
        ]

    def delete_ids(self, record_ids: Sequence[str]) -> int:
        deleted = 0
        for offset in range(0, len(record_ids), 500):
            batch = list(record_ids[offset : offset + 500])
            if not batch:
                continue
            placeholders = ",".join("?" for _ in batch)
            cursor = self.connection.execute(
                f"DELETE FROM events WHERE event_id IN ({placeholders})",
                batch,
            )
            deleted += cursor.rowcount
        self.connection.commit()
        return deleted

    def close(self) -> None:
        self.connection.close()
