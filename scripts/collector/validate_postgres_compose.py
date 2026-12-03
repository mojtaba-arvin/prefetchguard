"""Validate that disposable PostgreSQL Compose ports are loopback-only."""

from __future__ import annotations

import json
import sys
from typing import Any

EXPECTED_PORTS = {
    "primary": ("55432", "5432"),
    "standby": ("55433", "5432"),
}


def validate(config: dict[str, Any]) -> None:
    services = config.get("services")
    if not isinstance(services, dict):
        raise ValueError("Compose config must contain services")

    for service_name, (published_port, target_port) in EXPECTED_PORTS.items():
        service = services.get(service_name)
        if not isinstance(service, dict):
            raise ValueError(f"missing PostgreSQL service: {service_name}")
        ports = service.get("ports", [])
        matches = [
            port
            for port in ports
            if str(port.get("published")) == published_port
            and str(port.get("target")) == target_port
        ]
        if len(matches) != 1:
            raise ValueError(
                f"{service_name} must publish exactly {published_port}:{target_port}"
            )
        if matches[0].get("host_ip") != "127.0.0.1":
            raise ValueError(
                f"{service_name} published port must bind to 127.0.0.1"
            )

    for service_name, service in services.items():
        for port in service.get("ports", []):
            host_ip = port.get("host_ip")
            if host_ip not in ("127.0.0.1", "::1"):
                raise ValueError(
                    f"{service_name} publishes a port outside loopback: {host_ip!r}"
                )


def main() -> None:
    try:
        validate(json.load(sys.stdin))
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        print(f"invalid PostgreSQL Compose exposure: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    print("PostgreSQL Compose published ports are loopback-only.")


if __name__ == "__main__":
    main()
