from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_PATH = ROOT / "scripts" / "collector" / "validate_postgres_compose.py"
SPEC = importlib.util.spec_from_file_location("validate_postgres_compose", VALIDATOR_PATH)
VALIDATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VALIDATOR)
validate = VALIDATOR.validate


def compose_config(primary_host: str = "127.0.0.1", standby_host: str = "127.0.0.1"):
    return {
        "services": {
            "primary": {
                "ports": [
                    {
                        "published": "55432",
                        "target": 5432,
                        "host_ip": primary_host,
                        "protocol": "tcp",
                    }
                ]
            },
            "standby": {
                "ports": [
                    {
                        "published": "55433",
                        "target": 5432,
                        "host_ip": standby_host,
                        "protocol": "tcp",
                    }
                ]
            },
        }
    }


class PostgresComposeExposureTests(unittest.TestCase):
    def test_loopback_primary_and_standby_are_accepted(self):
        validate(compose_config())

    def test_wildcard_primary_binding_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "primary published port"):
            validate(compose_config(primary_host="0.0.0.0"))

    def test_wildcard_standby_binding_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "standby published port"):
            validate(compose_config(standby_host="0.0.0.0"))

    def test_duplicate_primary_mapping_is_rejected(self):
        config = compose_config()
        config["services"]["primary"]["ports"].append(
            dict(config["services"]["primary"]["ports"][0])
        )
        with self.assertRaisesRegex(ValueError, "must publish exactly"):
            validate(config)

    def test_missing_primary_host_binding_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "primary published port"):
            validate(compose_config(primary_host=None))

    def test_unexpected_published_port_is_rejected(self):
        config = compose_config()
        config["services"]["primary"]["ports"].append(
            {"published": "9999", "target": 9999, "host_ip": "0.0.0.0"}
        )
        with self.assertRaisesRegex(ValueError, "outside loopback"):
            validate(config)


if __name__ == "__main__":
    unittest.main()
