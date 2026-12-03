"""Keep the published OpenAPI contract aligned with implemented admin routes."""

from pathlib import Path
import unittest

import yaml

from prefetchguard_collector import Principal, SQLiteEventStore, SQLiteGrantRegistry, create_app


ADMIN_PATHS = {
    "/v1/admin/grants": {
        "post": ("AdminGrantRequest", {"issuer", "subject", "tenantId", "role"}),
        "delete": ("AdminGrantRequest", {"issuer", "subject", "tenantId", "role"}),
    },
    "/v1/admin/principals:disable": {
        "post": ("AdminPrincipalRequest", {"issuer", "subject"}),
    },
    "/v1/admin/principals:enable": {
        "post": ("AdminPrincipalRequest", {"issuer", "subject"}),
    },
    "/v1/admin/tokens:revoke": {
        "post": ("AdminTokenRevokeRequest", {"issuer", "tokenId"}),
    },
    "/v1/admin/audit": {"get": (None, set())},
}


class AdminOpenApiContractTests(unittest.TestCase):
    def test_openapi_documents_every_implemented_admin_operation(self):
        storage = SQLiteEventStore(":memory:")
        registry = SQLiteGrantRegistry(":memory:")
        admin = Principal(
            principal_id="openapi-admin",
            tenant_id="control-plane",
            permissions=frozenset({"identity:admin"}),
        )
        try:
            app = create_app(
                storage,
                auth_hook=lambda _request: admin,
                grant_registry=registry,
                admin_enabled=True,
            )
            implemented = {}
            for route in app.routes:
                if route.path.startswith("/v1/admin/"):
                    implemented.setdefault(route.path, set()).update(
                        method.lower() for method in route.methods
                    )
            document_path = Path(__file__).parents[1] / "openapi.yaml"
            document = yaml.safe_load(document_path.read_text(encoding="utf-8"))
            paths = document["paths"]

            self.assertEqual(set(implemented), set(ADMIN_PATHS))
            self.assertEqual(
                {path: set(methods) for path, methods in implemented.items()},
                {path: set(methods) for path, methods in ADMIN_PATHS.items()},
            )

            for path, operations in ADMIN_PATHS.items():
                for method, (schema_name, required_fields) in operations.items():
                    operation = paths[path][method]
                    self.assertEqual(operation["security"], [{"bearerAuth": []}])
                    self.assertIn("200", operation["responses"])
                    self.assertIn("401", operation["responses"])
                    self.assertIn("403", operation["responses"])
                    self.assertIn("404", operation["responses"])
                    self.assertIn("503", operation["responses"])
                    if schema_name:
                        request_schema = operation["requestBody"]["content"][
                            "application/json"
                        ]["schema"]
                        self.assertEqual(
                            request_schema["$ref"],
                            f"#/components/schemas/{schema_name}",
                        )
                        schema = document["components"]["schemas"][schema_name]
                        self.assertEqual(set(schema["required"]), required_fields)
                        self.assertFalse(schema["additionalProperties"])
            audit = paths["/v1/admin/audit"]["get"]
            parameters = {item["name"]: item for item in audit["parameters"]}
            self.assertEqual(parameters["limit"]["schema"]["maximum"], 1000)
            self.assertEqual(parameters["limit"]["schema"]["minimum"], 1)
            self.assertEqual(
                document["components"]["schemas"]["AdminAuditPage"]["required"],
                ["items", "nextCursor"],
            )
        finally:
            storage.close()
            registry.close()


if __name__ == "__main__":
    unittest.main()
