"""Offline tests for the optional OIDC/JWKS collector principal provider."""

import asyncio
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError

from prefetchguard_collector import (
    OidcPrincipalProvider,
    SQLiteEventStore,
    TenantGrant,
    create_app,
)

ISSUER = "https://issuer.example"
AUDIENCE = "prefetchguard-collector"


class OidcPrincipalProviderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other_private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        public_key = cls.private_key.public_key()

        class FakeJwkClient:
            failure = None

            def __init__(self, _uri, **_kwargs):
                self.key = public_key

            def get_signing_key_from_jwt(self, token):
                if type(self).failure == "connection":
                    raise PyJWKClientConnectionError("JWKS unavailable")
                if jwt.get_unverified_header(token).get("kid") != "test-key":
                    raise PyJWKClientError("unknown signing key")
                return SimpleNamespace(key=self.key)

        cls.fake_jwk_client = FakeJwkClient

    def setUp(self):
        self.patcher = patch("jwt.PyJWKClient", self.fake_jwk_client)
        self.patcher.start()
        self.fake_jwk_client.failure = None

    def tearDown(self):
        self.fake_jwk_client.failure = None
        self.patcher.stop()

    def make_token(self, key=None, kid="test-key", **overrides):
        now = int(time.time())
        claims = {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": "operator-123",
            "exp": now + 300,
            "iat": now,
            "jti": "token-123",
        }
        claims.update(overrides)
        return jwt.encode(
            claims,
            self.private_key if key is None else key,
            algorithm="RS256",
            headers={"kid": kid},
        )

    @staticmethod
    def request(token=None, tenant=None):
        headers = []
        if token is not None:
            headers.append((b"authorization", f"Bearer {token}".encode("ascii")))
        if tenant is not None:
            headers.append((b"x-prefetchguard-tenant", tenant.encode("ascii")))
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/v1/events",
            "raw_path": b"/v1/events",
            "query_string": b"",
            "headers": headers,
            "client": ("testclient", 50000),
            "server": ("testserver", 80),
        }
        from starlette.requests import Request

        return Request(scope)

    def provider(self, resolver=None, **kwargs):
        if resolver is None:
            resolver = lambda _issuer, _subject, _token_id: [
                TenantGrant("tenant-a", frozenset({"reader"}))
            ]
        return OidcPrincipalProvider(
            issuer=ISSUER,
            audience=AUDIENCE,
            jwks_url="https://issuer.example/.well-known/jwks.json",
            grant_resolver=resolver,
            role_permissions={
                "reader": {"events:read"},
                "writer": {"events:ingest"},
                "operator": {"events:read", "events:ingest"},
            },
            **kwargs,
        )

    def test_valid_verified_token_maps_only_server_side_grants(self):
        provider = self.provider()
        principal = asyncio.run(provider(self.request(self.make_token())))
        self.assertIsNotNone(principal)
        self.assertEqual(principal.tenant_id, "tenant-a")
        self.assertEqual(principal.permissions, frozenset({"events:read"}))
        self.assertTrue(principal.principal_id.startswith("oidc-"))
        self.assertNotIn("operator-123", principal.principal_id)

    def test_invalid_signature_and_unknown_signing_key_are_rejected(self):
        provider = self.provider()
        invalid_signature = self.make_token(key=self.other_private_key)
        unknown_key = self.make_token(kid="unknown-key")
        self.assertIsNone(asyncio.run(provider(self.request(invalid_signature))))
        self.assertIsNone(asyncio.run(provider(self.request(unknown_key))))

    def test_invalid_issuer_audience_expiry_and_missing_token_id_are_rejected(self):
        provider = self.provider()
        now = int(time.time())
        invalid_claims = (
            {"iss": "https://untrusted.example"},
            {"aud": "another-service"},
            {"exp": now - 60},
            {"jti": ""},
        )
        for claims in invalid_claims:
            with self.subTest(claims=claims):
                token = self.make_token(**claims)
                self.assertIsNone(asyncio.run(provider(self.request(token))))

    def test_hmac_and_none_algorithms_are_rejected_at_configuration(self):
        for algorithm in ("HS256", "none"):
            with self.subTest(algorithm=algorithm):
                with self.assertRaises(ValueError):
                    self.provider(algorithms=(algorithm,))

    def test_missing_bearer_credential_is_rejected(self):
        self.assertIsNone(asyncio.run(self.provider()(self.request())))

    def test_revoked_token_or_removed_grant_is_rejected(self):
        observed = []

        def resolver(issuer, subject, token_id):
            observed.append((issuer, subject, token_id))
            return []

        provider = self.provider(resolver)
        self.assertIsNone(asyncio.run(provider(self.request(self.make_token()))))
        self.assertEqual(observed, [(ISSUER, "operator-123", "token-123")])

    def test_tenant_header_only_selects_a_server_authorized_grant(self):
        grants = [
            TenantGrant("tenant-a", frozenset({"reader"})),
            TenantGrant("tenant-b", frozenset({"writer"})),
        ]
        provider = self.provider(lambda *_args: grants)
        token = self.make_token()
        self.assertIsNone(asyncio.run(provider(self.request(token))))
        selected = asyncio.run(provider(self.request(token, tenant="tenant-b")))
        self.assertEqual(selected.tenant_id, "tenant-b")
        self.assertEqual(selected.permissions, frozenset({"events:ingest"}))
        self.assertIsNone(asyncio.run(provider(self.request(token, tenant="tenant-c"))))

    def test_unknown_server_role_fails_closed(self):
        provider = self.provider(
            lambda *_args: [TenantGrant("tenant-a", frozenset({"unmapped-role"}))]
        )
        self.assertIsNone(asyncio.run(provider(self.request(self.make_token()))))

    def test_async_grant_resolver_is_supported(self):
        async def resolver(_issuer, _subject, _token_id):
            return [TenantGrant("tenant-a", frozenset({"operator"}))]

        provider = self.provider(resolver)
        principal = asyncio.run(provider(self.request(self.make_token())))
        self.assertEqual(
            principal.permissions, frozenset({"events:read", "events:ingest"})
        )

    def test_grant_resolver_timeout_fails_closed(self):
        async def resolver(_issuer, _subject, _token_id):
            await asyncio.sleep(0.05)
            return [TenantGrant("tenant-a", frozenset({"reader"}))]

        provider = self.provider(resolver, grant_timeout_seconds=0.001)
        with self.assertRaises(TimeoutError):
            asyncio.run(provider(self.request(self.make_token())))

    def test_jwks_outage_is_distinguished_from_invalid_credentials(self):
        self.fake_jwk_client.failure = "connection"
        provider = self.provider()
        with self.assertRaisesRegex(RuntimeError, "identity key service unavailable"):
            asyncio.run(provider(self.request(self.make_token())))

    def test_fastapi_auth_hook_enforces_mapped_permissions(self):
        store = SQLiteEventStore(":memory:")
        provider = self.provider()
        app = create_app(store, auth_hook=provider)
        client = TestClient(app)
        token = self.make_token()
        try:
            read_response = client.get(
                "/v1/events", headers={"Authorization": f"Bearer {token}"}
            )
            self.assertEqual(read_response.status_code, 200)
            ingest_response = client.post(
                "/v1/events:batch",
                content=b"{}",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )
            self.assertEqual(ingest_response.status_code, 403)
        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()
