"""Authenticated, privacy-safe synthetic Langflow API acceptance runner."""

# isort: off
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any
# isort: on


BASE_URL = os.environ.get("LANGFLOW_BASE_URL", "http://127.0.0.1:7860").rstrip("/")
ACCESS_TOKEN = os.environ["LANGFLOW_ACCESS_TOKEN"]
API_KEY = os.environ["LANGFLOW_API_KEY"]
CONTAINER = os.environ["LANGFLOW_CONTAINER_NAME"]
IMAGE_REF = os.environ["LANGFLOW_IMAGE_REF"]
ADAPTER_REVISION = os.environ["LANGFLOW_ADAPTER_REVISION"]
CHECKOUT_SHA = os.environ["LANGFLOW_CI_CHECKOUT_SHA"]
COUNTER_PATH = "/tmp/prefetchguard-invocations.txt"
CANCELLATION_COUNTER_PATH = "/tmp/prefetchguard-cancellations.txt"
SUMMARY_PATH = Path(
    os.environ.get(
        "LANGFLOW_SUMMARY_PATH",
        "tests/integration/langflow/.work/summary.json",
    )
)

ALLOW_POLICY = """schemaVersion: "1.0.0"
policyId: langflow-api-allow
version: "1"
defaultAction: deny
rules:
  - id: allow-synthetic-rag
    priority: 10
    enabled: true
    when:
      minConfidence: 0.8
      resourceCategories:
        - rag_document_reference
    then:
      result: allow
      reasonCode: safe_prefetch
"""

DENY_POLICY = """schemaVersion: "1.0.0"
policyId: langflow-api-deny
version: "1"
defaultAction: deny
rules: []
"""

DEFER_POLICY = """schemaVersion: "1.0.0"
policyId: langflow-api-defer
version: "1"
defaultAction: defer
rules: []
"""


class LangflowApi:
    def __init__(self, base_url: str, access_token: str, api_key: str) -> None:
        self.base_url = base_url
        self.access_token = access_token
        self.api_key = api_key

    def request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> tuple[int, bytes]:
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "x-api-key": self.api_key,
        }
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    def json(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        status, body = self.request(method, path, payload)
        if not 200 <= status < 300:
            raise RuntimeError(f"Langflow API {method} {path} returned HTTP {status}")
        try:
            return json.loads(body)
        except json.JSONDecodeError as error:
            raise RuntimeError(f"Langflow API {method} {path} returned invalid JSON") from error


def find_component(registry: Any, component_name: str) -> dict[str, Any]:
    matches: list[dict[str, Any]] = []

    def visit(value: Any) -> None:
        if isinstance(value, dict):
            if (
                value.get("name") == component_name
                and isinstance(value.get("template"), dict)
                and isinstance(value.get("outputs"), list)
            ):
                matches.append(value)
            candidate = value.get(component_name)
            if (
                isinstance(candidate, dict)
                and isinstance(candidate.get("template"), dict)
                and isinstance(candidate.get("outputs"), list)
            ):
                matches.append(candidate)
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(registry)
    unique = {id(item): item for item in matches}
    if len(unique) != 1:
        raise RuntimeError(
            f"Expected exactly one registered component named {component_name}; found {len(unique)}"
        )
    return copy.deepcopy(next(iter(unique.values())))


def make_node(
    component_name: str,
    definition: dict[str, Any],
    node_id: str,
    position: tuple[int, int],
    values: dict[str, Any],
) -> dict[str, Any]:
    node_definition = copy.deepcopy(definition)
    node_definition["id"] = node_id
    template = node_definition.get("template")
    if not isinstance(template, dict):
        raise RuntimeError(f"Component {component_name} has no input template")
    for field_name, value in values.items():
        field = template.get(field_name)
        if not isinstance(field, dict):
            raise RuntimeError(
                f"Component {component_name} is missing the expected input {field_name}"
            )
        field["value"] = value

    x, y = position
    return {
        "id": node_id,
        "type": "genericNode",
        "position": {"x": x, "y": y},
        "data": {
            "type": component_name,
            "node": node_definition,
            "id": node_id,
        },
        "selected": False,
        "width": 384,
        "height": 320,
        "positionAbsolute": {"x": x, "y": y},
        "dragging": False,
        "measured": {"width": 384, "height": 320},
    }


def make_edge(
    source_id: str,
    source_component: str,
    source_definition: dict[str, Any],
    source_output_name: str,
    target_id: str,
    target_definition: dict[str, Any],
    target_input_name: str,
) -> dict[str, Any]:
    source_output = next(
        (
            item
            for item in source_definition.get("outputs", [])
            if item.get("name") == source_output_name
        ),
        None,
    )
    target_input = target_definition.get("template", {}).get(target_input_name)
    if source_output is None or not isinstance(target_input, dict):
        raise RuntimeError("Unable to resolve the requested flow connection")

    output_types = source_output.get("types") or ["Retriever"]
    input_types = target_input.get("input_types") or ["Retriever"]
    source_handle = {
        "dataType": source_component,
        "id": source_id,
        "name": source_output_name,
        "output_types": output_types,
    }
    target_handle = {
        "fieldName": target_input_name,
        "id": target_id,
        "inputTypes": input_types,
        "type": target_input.get("type", "other"),
    }
    source_handle_text = json.dumps(source_handle, separators=(",", ":"))
    target_handle_text = json.dumps(target_handle, separators=(",", ":"))
    return {
        "source": source_id,
        "sourceHandle": source_handle_text,
        "target": target_id,
        "targetHandle": target_handle_text,
        "data": {
            "sourceHandle": source_handle,
            "targetHandle": target_handle,
        },
        "id": f"reactflow__edge-{source_id}-{source_output_name}-{target_id}-{target_input_name}",
        "type": "default",
        "className": "",
        "animated": False,
    }


def create_flow(
    api: LangflowApi,
    name: str,
    source_name: str,
    source_definition: dict[str, Any],
    target_name: str,
    target_definition: dict[str, Any],
    target_input_name: str,
    source_values: dict[str, Any],
    target_values: dict[str, Any],
) -> tuple[str, str, str]:
    source_id = f"{source_name}-{uuid.uuid4().hex[:8]}"
    target_id = f"{target_name}-{uuid.uuid4().hex[:8]}"
    source_node = make_node(source_name, source_definition, source_id, (0, 0), source_values)
    target_node = make_node(target_name, target_definition, target_id, (560, 0), target_values)
    source_output_name = source_definition["outputs"][0]["name"]
    edge = make_edge(
        source_id,
        source_name,
        source_definition,
        source_output_name,
        target_id,
        target_definition,
        target_input_name,
    )
    payload = {
        "name": name,
        "description": "Synthetic CI-only PrefetchGuard consumer acceptance flow.",
        "data": {
            "nodes": [source_node, target_node],
            "edges": [edge],
            "viewport": {"x": 0, "y": 0, "zoom": 1},
        },
        "is_component": False,
    }
    flow = api.json("POST", "/api/v1/flows/", payload)
    flow_id = flow.get("id") or flow.get("flow_id")
    if not isinstance(flow_id, str) or not flow_id:
        raise RuntimeError("Langflow did not return a flow ID")
    return flow_id, source_id, target_id


def docker_counter(action: str) -> int:
    if action == "reset":
        subprocess.run(
            [
                "docker",
                "exec",
                CONTAINER,
                "sh",
                "-c",
                f"printf 0 > {COUNTER_PATH}; printf 0 > {CANCELLATION_COUNTER_PATH}",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        return 0
    result = subprocess.run(
        ["docker", "exec", CONTAINER, "cat", COUNTER_PATH],
        check=True,
        capture_output=True,
        text=True,
    )
    try:
        return int(result.stdout.strip())
    except ValueError as error:
        raise RuntimeError("Synthetic retriever counter was not an integer") from error


def docker_cancellation_counter() -> int:
    result = subprocess.run(
        ["docker", "exec", CONTAINER, "cat", CANCELLATION_COUNTER_PATH],
        check=True,
        capture_output=True,
        text=True,
    )
    try:
        return int(result.stdout.strip())
    except ValueError as error:
        raise RuntimeError("Synthetic cancellation counter was not an integer") from error


def assert_host_triggered_cancellation(
    api: LangflowApi,
    synthetic_definition: dict[str, Any],
    guard_definition: dict[str, Any],
    flow_ids: list[str],
) -> dict[str, Any]:
    flow_id, _, _ = create_flow(
        api,
        "PrefetchGuard Host Cancellation Acceptance",
        "SyntheticRetriever",
        synthetic_definition,
        "PrefetchGuardRetriever",
        guard_definition,
        "retriever",
        {"test_mode": "slow"},
        {
            "query": "synthetic cancellation probe",
            "policy_yaml": ALLOW_POLICY,
            "confidence": 0.95,
            "resource_category": "rag_document_reference",
            "policy_timeout_seconds": 1.0,
            "retriever_timeout_seconds": 60.0,
        },
    )
    flow_ids.append(flow_id)
    docker_counter("reset")
    started = api.json(
        "POST",
        "/api/v2/workflows",
        {
            "flow_id": flow_id,
            "input_value": "synthetic cancellation probe",
            "mode": "background",
            "session_id": uuid.uuid4().hex,
        },
    )
    job_id = started.get("job_id") if isinstance(started, dict) else None
    if not isinstance(job_id, str) or not job_id:
        raise RuntimeError("Langflow Workflow API did not return a background job ID")

    def workflow_status() -> str:
        value = api.json(
            "GET",
            f"/api/v2/workflows?job_id={urllib.parse.quote(job_id)}",
        )
        status_value = value.get("status") if isinstance(value, dict) else None
        if not isinstance(status_value, str):
            raise RuntimeError("Langflow Workflow API returned no background job status")
        return status_value

    deadline = time.monotonic() + 20.0
    try:
        while time.monotonic() < deadline:
            status = workflow_status()
            invocations = docker_counter("read")
            if status == "in_progress" and invocations == 1:
                break
            if status in {"completed", "failed", "timed_out", "cancelled"}:
                raise RuntimeError(
                    f"Cancellation probe finished before stop; terminal status={status}, "
                    f"retriever invocations={invocations}"
                )
            time.sleep(0.1)
        else:
            raise RuntimeError("Cancellation probe never entered the retriever before deadline")

        stop_result = api.json(
            "POST",
            "/api/v2/workflows/stop",
            {"job_id": job_id},
        )
        if not isinstance(stop_result, dict) or stop_result.get("job_id") != job_id:
            raise RuntimeError("Langflow did not acknowledge stopping the requested job")

        while time.monotonic() < deadline:
            status = workflow_status()
            cancellations = docker_cancellation_counter()
            if status == "cancelled" and cancellations == 1:
                return {
                    "scenario": "host-triggered-cancellation",
                    "job_status": status,
                    "retriever_invocations": docker_counter("read"),
                    "cancellation_signals": cancellations,
                    "passed": True,
                }
            if status in {"completed", "failed", "timed_out"}:
                raise RuntimeError(
                    f"Cancellation probe reached {status}; cancellation signals={cancellations}"
                )
            time.sleep(0.1)
        raise RuntimeError("Langflow background job did not confirm cancellation before deadline")
    finally:
        try:
            status = workflow_status()
            if status in {"queued", "in_progress", "suspended"}:
                api.json("POST", "/api/v2/workflows/stop", {"job_id": job_id})
        except Exception:
            pass


def run_flow(
    api: LangflowApi,
    flow_id: str,
    output_component: str,
    tweaks: dict[str, dict[str, Any]] | None = None,
) -> tuple[int, bytes]:
    payload = {
        "input_value": "synthetic integration input",
        "input_type": "text",
        "output_type": "any",
        "output_component": output_component,
        "tweaks": tweaks or {},
        "session_id": uuid.uuid4().hex,
    }
    return api.request("POST", f"/api/v1/run/{flow_id}?stream=false", payload)


def response_error_detail(body: bytes) -> str:
    try:
        payload = json.loads(body)
    except (TypeError, ValueError):
        return body.decode("utf-8", errors="replace")[:500]
    if isinstance(payload, dict):
        for key in ("detail", "message", "error"):
            value = payload.get(key)
            if isinstance(value, str):
                return value[:500]
    return json.dumps(payload, sort_keys=True)[:500]


def assert_case(
    api: LangflowApi,
    synthetic_definition: dict[str, Any],
    guard_definition: dict[str, Any],
    flow_ids: list[str],
    *,
    name: str,
    mode: str,
    policy: str,
    expected_invocations: int,
    expected_success: bool,
    expected_error: str | None = None,
    policy_timeout_seconds: float = 1.0,
    resource_category: str = "rag_document_reference",
) -> dict[str, Any]:
    flow_id, _, output_component = create_flow(
        api,
        f"PrefetchGuard Synthetic API Acceptance {name}",
        "SyntheticRetriever",
        synthetic_definition,
        "PrefetchGuardRetriever",
        guard_definition,
        "retriever",
        {"test_mode": mode},
        {
            "query": "synthetic query",
            "policy_yaml": policy,
            "confidence": 0.95,
            "resource_category": resource_category,
            "policy_timeout_seconds": policy_timeout_seconds,
            "retriever_timeout_seconds": 1.0,
        },
    )
    flow_ids.append(flow_id)
    docker_counter("reset")
    status, body = run_flow(api, flow_id, output_component)
    actual_invocations = docker_counter("read")
    if expected_success and not 200 <= status < 300:
        raise RuntimeError(f"{name}: expected HTTP success, got {status}")
    if not expected_success and 200 <= status < 300:
        raise RuntimeError(f"{name}: expected a guarded flow error, got HTTP {status}")
    if expected_error and expected_error not in body.decode("utf-8", errors="replace"):
        raise RuntimeError(f"{name}: expected guarded error marker was not returned")
    if actual_invocations != expected_invocations:
        detail = response_error_detail(body)
        raise RuntimeError(
            f"{name}: expected {expected_invocations} retriever calls, got "
            f"{actual_invocations}; HTTP {status}; response={detail}"
        )
    return {
        "scenario": name,
        "http_status": status,
        "expected_invocations": expected_invocations,
        "actual_invocations": actual_invocations,
        "passed": True,
    }


def assert_policy_override_refused(
    api: LangflowApi,
    synthetic_definition: dict[str, Any],
    guard_definition: dict[str, Any],
    flow_ids: list[str],
) -> dict[str, Any]:
    flow_id, _, guard_id = create_flow(
        api,
        "PrefetchGuard Policy Override Refusal",
        "SyntheticRetriever",
        synthetic_definition,
        "PrefetchGuardRetriever",
        guard_definition,
        "retriever",
        {"test_mode": "normal"},
        {
            "query": "synthetic policy override probe",
            "policy_yaml": DENY_POLICY,
            "confidence": 0.95,
            "resource_category": "rag_document_reference",
            "policy_timeout_seconds": 1.0,
            "retriever_timeout_seconds": 1.0,
        },
    )
    flow_ids.append(flow_id)
    docker_counter("reset")
    status, body = run_flow(
        api,
        flow_id,
        guard_id,
        tweaks={guard_id: {"policy_yaml": ALLOW_POLICY}},
    )
    actual_invocations = docker_counter("read")
    if status != 422 or b"TWEAKS_REFUSED" not in body or actual_invocations != 0:
        detail = response_error_detail(body)
        raise RuntimeError(
            "Policy override was not refused: "
            f"HTTP {status}, retriever calls {actual_invocations}; response={detail}"
        )
    return {
        "scenario": "policy-override-refused",
        "http_status": status,
        "expected_invocations": 0,
        "actual_invocations": actual_invocations,
        "passed": True,
    }


def main() -> int:
    results: list[dict[str, Any]] = []
    flow_ids: list[str] = []
    api = LangflowApi(BASE_URL, ACCESS_TOKEN, API_KEY)
    summary: dict[str, Any] = {
        "langflow_image": IMAGE_REF,
        "adapter_revision": ADAPTER_REVISION,
        "ci_checkout_sha": CHECKOUT_SHA,
        "scenarios": results,
        "passed": False,
    }
    try:
        version = api.json("GET", "/api/v1/version")
        version_value = version.get("version") if isinstance(version, dict) else None
        if version_value != "1.14.0":
            raise RuntimeError(f"Expected Langflow 1.14.0, received {version_value!r}")

        registry = api.json("GET", "/api/v1/all")
        guard_definition = find_component(registry, "PrefetchGuardRetriever")
        synthetic_definition = find_component(registry, "SyntheticRetriever")
        bypass_definition = find_component(registry, "SyntheticBypassProbe")
        summary["registered_components"] = [
            "PrefetchGuardRetriever",
            "SyntheticRetriever",
            "SyntheticBypassProbe",
        ]

        scenarios = [
            ("allow", "normal", ALLOW_POLICY, 1, True, None, 1.0, "rag_document_reference"),
            (
                "deny",
                "normal",
                DENY_POLICY,
                0,
                False,
                "prefetch candidate blocked by policy",
                1.0,
                "rag_document_reference",
            ),
            (
                "defer",
                "normal",
                DEFER_POLICY,
                0,
                False,
                "prefetch candidate blocked by policy",
                1.0,
                "rag_document_reference",
            ),
            (
                "policy-timeout",
                "normal",
                ALLOW_POLICY.replace("rag_document_reference", "rag_document_reference_slow"),
                0,
                False,
                "timed out",
                0.001,
                "rag_document_reference_slow",
            ),
            (
                "malformed-decision",
                "normal",
                ALLOW_POLICY.replace("rag_document_reference", "rag_document_reference_malformed"),
                0,
                False,
                "Decision",
                1.0,
                "rag_document_reference_malformed",
            ),
            (
                "evaluator-exception",
                "normal",
                ALLOW_POLICY.replace("rag_document_reference", "rag_document_reference_raise"),
                0,
                False,
                "synthetic evaluator failure",
                1.0,
                "rag_document_reference_raise",
            ),
            (
                "retriever-exception",
                "retriever-error",
                ALLOW_POLICY.replace(
                    "rag_document_reference", "rag_document_reference_retriever_error"
                ),
                1,
                False,
                None,
                1.0,
                "rag_document_reference_retriever_error",
            ),
        ]
        for scenario in scenarios:
            name, mode, policy, count, success, error, timeout, category = scenario
            results.append(
                assert_case(
                    api,
                    synthetic_definition,
                    guard_definition,
                    flow_ids,
                    name=name,
                    mode=mode,
                    policy=policy,
                    expected_invocations=count,
                    expected_success=success,
                    expected_error=error,
                    policy_timeout_seconds=timeout,
                    resource_category=category,
                )
            )

        results.append(
            assert_policy_override_refused(api, synthetic_definition, guard_definition, flow_ids)
        )

        bypass_flow, _, bypass_output_component = create_flow(
            api,
            "PrefetchGuard Deliberate Bypass Sentinel",
            "SyntheticRetriever",
            synthetic_definition,
            "SyntheticBypassProbe",
            bypass_definition,
            "retriever",
            {"test_mode": "normal"},
            {},
        )
        flow_ids.append(bypass_flow)
        docker_counter("reset")
        bypass_status, bypass_body = run_flow(api, bypass_flow, bypass_output_component)
        bypass_count = docker_counter("read")
        if not 200 <= bypass_status < 300 or bypass_count != 1:
            detail = response_error_detail(bypass_body)
            raise RuntimeError(
                "Unguarded bypass sentinel failed: "
                f"HTTP {bypass_status}, retriever calls {bypass_count}; response={detail}"
            )
        try:
            if bypass_count != 0:
                raise AssertionError("guarded zero-call expectation rejected the bypass")
        except AssertionError:
            bypass_detected = True
        else:
            raise RuntimeError("Invocation counter failed to detect a deliberate bypass")
        results.append(
            {
                "scenario": "deliberate-bypass-sentinel",
                "http_status": bypass_status,
                "expected_invocations": 1,
                "actual_invocations": bypass_count,
                "guard_bypass_would_fail_zero-call_assertion": bypass_detected,
                "passed": True,
            }
        )
        results.append(
            assert_host_triggered_cancellation(
                api,
                synthetic_definition,
                guard_definition,
                flow_ids,
            )
        )
        summary["passed"] = True
        return 0
    finally:
        for flow_id in flow_ids:
            try:
                api.request("DELETE", f"/api/v1/flows/{flow_id}")
            except Exception:
                pass
        SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
        SUMMARY_PATH.write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"Langflow API acceptance failed: {type(error).__name__}: {error}", file=sys.stderr)
        raise
