"""Two-person offline break-glass recovery tests."""

import asyncio
import base64
import json
import os
import sqlite3
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.requests import Request

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from prefetchguard_collector import OidcPrincipalProvider, SQLiteGrantRegistry
from prefetchguard_collector.admin import recover_admin_from_files
from prefetchguard_collector.recovery import canonical_payload, verify_recovery_approval

ISSUER = "https://identity.example.test/"
ROLE = "collector-admin"


class OfflineAdminRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.approval_path = self.root / "approval.json"
        self.trust_path = self.root / "trusted-keys.json"
        self.database_path = self.root / "grants.sqlite3"
        self.ledger_path = self.root / "replay-ledger"
        self.ledger_path.mkdir(mode=0o700)
        if os.name == "posix":
            self.ledger_path.chmod(0o700)
        self.private_keys = {
            "ops-a": Ed25519PrivateKey.generate(),
            "ops-b": Ed25519PrivateKey.generate(),
        }
        self._write_trust()
        self.payload = self._payload()
        self._write_approval(self.payload)

    def tearDown(self):
        self.temp.cleanup()

    def _payload(self, *, expires_in: int = 240) -> dict[str, str]:
        now = datetime.now(timezone.utc)
        return {
            "nonce": os.urandom(32).hex(),
            "issuedAt": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
            "expiresAt": (now + timedelta(seconds=expires_in))
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z"),
            "issuer": ISSUER,
            "subject": "emergency-admin-subject",
            "tenantId": "control-plane",
            "role": ROLE,
            "incidentId": "INC-2026-001",
        }

    def _write_trust(self, *, required: int = 2):
        keys = []
        for key_id, private_key in self.private_keys.items():
            public_key = private_key.public_key().public_bytes(
                serialization.Encoding.Raw,
                serialization.PublicFormat.Raw,
            )
            keys.append({
                "keyId": key_id,
                "publicKey": base64.b64encode(public_key).decode("ascii"),
            })
        self._write_json(
            self.trust_path,
            {
                "version": "1.0.0",
                "requiredApprovals": required,
                "allowedAdminRoles": [ROLE],
                "keys": keys,
            },
        )

    def _write_approval(self, payload, *, signatures_from=None):
        signers = self.private_keys if signatures_from is None else signatures_from
        signed = canonical_payload(payload)
        signatures = [
            {
                "keyId": key_id,
                "signature": base64.b64encode(private_key.sign(signed)).decode("ascii"),
            }
            for key_id, private_key in signers.items()
        ]
        self._write_json(
            self.approval_path,
            {"version": "1.0.0", "payload": payload, "signatures": signatures},
        )

    @staticmethod
    def _write_json(path: Path, value):
        path.write_text(json.dumps(value), encoding="utf-8")
        if os.name == "posix":
            path.chmod(0o600)

    def _recover(self, *, apply=True):
        return recover_admin_from_files(
            str(self.database_path),
            self.approval_path,
            self.trust_path,
            self.ledger_path,
            apply=apply,
        )

    def test_dry_run_verifies_two_approvals_without_mutation(self):
        approval, applied = self._recover(apply=False)
        self.assertFalse(applied)
        self.assertEqual(len(approval.approver_key_ids), 2)
        self.assertFalse(self.database_path.exists())
        self.assertEqual(list(self.ledger_path.iterdir()), [])

    def test_apply_grants_exact_role_and_records_minimized_audit(self):
        approval, applied = self._recover()
        self.assertTrue(applied)
        registry = SQLiteGrantRegistry(str(self.database_path))
        try:
            grants = registry.resolve_grants(
                ISSUER, self.payload["subject"], "new-token-id"
            )
            self.assertEqual(len(grants), 1)
            self.assertEqual(grants[0].tenant_id, "control-plane")
            self.assertEqual(grants[0].roles, frozenset({ROLE}))
            audit = registry.audit_entries()
            self.assertEqual(audit[-1]["action"], "break_glass_admin_recovered")
            self.assertNotIn(self.payload["subject"], repr(audit))
            self.assertNotIn("new-token-id", repr(audit))
            self.assertTrue(
                audit[-1]["actor_principal_id"].startswith("offline-recovery:")
            )
            self.assertIn("incident:INC-2026-001", audit[-1]["actor_principal_id"])
        finally:
            registry.close()
        self.assertEqual(len(list(self.ledger_path.iterdir())), 1)
        self.assertEqual(len(approval.approver_key_ids), 2)

    def test_replay_is_rejected(self):
        self._recover()
        with self.assertRaises(FileExistsError):
            self._recover()

    def test_insufficient_approvals_are_rejected(self):
        self._write_approval(
            self.payload,
            signatures_from={"ops-a": self.private_keys["ops-a"]},
        )
        with self.assertRaisesRegex(PermissionError, "threshold"):
            self._recover()

    def test_invalid_signature_is_rejected(self):
        self._write_approval(self.payload)
        approval = json.loads(self.approval_path.read_text(encoding="utf-8"))
        approval["signatures"][0]["signature"] = base64.b64encode(
            os.urandom(64)
        ).decode("ascii")
        self._write_json(self.approval_path, approval)
        with self.assertRaisesRegex(PermissionError, "signature"):
            self._recover()

    def test_expired_approval_is_rejected(self):
        old = datetime.now(timezone.utc) - timedelta(minutes=10)
        self.payload["issuedAt"] = (old - timedelta(seconds=30)).isoformat().replace(
            "+00:00", "Z"
        )
        self.payload["expiresAt"] = (old + timedelta(seconds=30)).isoformat().replace(
            "+00:00", "Z"
        )
        self._write_approval(self.payload)
        with self.assertRaisesRegex(PermissionError, "expired"):
            self._recover()

    def test_role_outside_allowlist_is_rejected(self):
        self.payload["role"] = "events:ingest"
        self._write_approval(self.payload)
        with self.assertRaisesRegex(ValueError, "payload"):
            self._recover()

    def test_existing_active_admin_prevents_recovery(self):
        registry = SQLiteGrantRegistry(str(self.database_path))
        token = registry.issue_bootstrap_token()
        registry.bootstrap_admin(
            token, ISSUER, "existing-admin", "control-plane", ROLE
        )
        before = registry.audit_entries()
        registry.close()

        with self.assertRaisesRegex(RuntimeError, "active admin"):
            self._recover()

        registry = SQLiteGrantRegistry(str(self.database_path))
        try:
            self.assertEqual(registry.audit_entries(), before)
            self.assertEqual(
                registry.resolve_grants(ISSUER, self.payload["subject"], "token"),
                [],
            )
        finally:
            registry.close()
        # The approval is burned even though the guard prevented mutation.
        self.assertEqual(len(list(self.ledger_path.iterdir())), 1)

    def test_corrupt_registry_fails_before_consuming_approval(self):
        self.database_path.write_bytes(b"not a sqlite database")
        with self.assertRaises(sqlite3.DatabaseError):
            self._recover()
        self.assertEqual(list(self.ledger_path.iterdir()), [])


    def test_recovered_admin_grant_authenticates_through_oidc_provider(self):
        self._recover()
        registry = SQLiteGrantRegistry(str(self.database_path))
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        public_key = private_key.public_key()

        class FakeJwkClient:
            def __init__(self, _url, **_kwargs):
                pass

            def get_signing_key_from_jwt(self, _token):
                return SimpleNamespace(key=public_key)

        now = int(time.time())
        token = jwt.encode(
            {
                "iss": ISSUER,
                "aud": "prefetchguard-collector",
                "sub": self.payload["subject"],
                "exp": now + 300,
                "iat": now,
                "jti": "post-recovery-token",
            },
            private_key,
            algorithm="RS256",
            headers={"kid": "recovery-test"},
        )
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "https",
            "path": "/v1/events",
            "raw_path": b"/v1/events",
            "query_string": b"",
            "headers": [
                (b"authorization", f"Bearer {token}".encode("ascii"))
            ],
            "client": ("testclient", 50000),
            "server": ("testserver", 443),
        }
        try:
            with patch("jwt.PyJWKClient", FakeJwkClient):
                provider = OidcPrincipalProvider(
                    issuer=ISSUER,
                    audience="prefetchguard-collector",
                    jwks_url=ISSUER + ".well-known/jwks.json",
                    grant_resolver=registry.resolve_grants,
                    role_permissions={ROLE: {"identity:admin"}},
                    algorithms=("RS256",),
                )
                principal = asyncio.run(provider(Request(scope)))
            self.assertIsNotNone(principal)
            self.assertEqual(principal.tenant_id, "control-plane")
            self.assertTrue(principal.allows("identity:admin"))
        finally:
            registry.close()

    def test_malformed_approval_payload_is_rejected(self):
        malformed = dict(self.payload)
        malformed.pop("incidentId")
        self._write_approval(malformed)
        with self.assertRaisesRegex(ValueError, "payload"):
            self._recover(apply=False)

    def test_trust_file_rejects_a_threshold_above_available_keys(self):
        self._write_trust(required=3)
        with self.assertRaisesRegex(ValueError, "threshold"):
            verify_recovery_approval(self.approval_path, self.trust_path)

    def test_unprotected_approval_file_is_rejected(self):
        if os.name != "posix":
            self.skipTest("owner-only mode bits are POSIX-specific")
        self.approval_path.chmod(0o644)
        with self.assertRaisesRegex(PermissionError, "0600"):
            self._recover(apply=False)


if __name__ == "__main__":
    unittest.main()
