from __future__ import annotations

from pathlib import Path

import yaml


WORKFLOW_DIRECTORY = Path(".github/workflows")
DATASET_WORKFLOW = WORKFLOW_DIRECTORY / "sync-huggingface-dataset.yml"


def validate_workflows() -> int:
    paths = sorted(
        path
        for pattern in ("*.yml", "*.yaml")
        for path in WORKFLOW_DIRECTORY.glob(pattern)
    )
    if not paths:
        raise SystemExit("No GitHub Actions workflow files were found.")

    for path in paths:
        try:
            document = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        except yaml.YAMLError as exc:
            raise SystemExit(f"{path}: invalid YAML: {exc}") from exc

        if not isinstance(document, dict):
            raise SystemExit(f"{path}: workflow document must be a mapping.")
        if "on" not in document:
            raise SystemExit(f"{path}: missing top-level 'on' trigger declaration.")
        if not isinstance(document.get("jobs"), dict) or not document["jobs"]:
            raise SystemExit(f"{path}: missing or empty top-level 'jobs' mapping.")

    dataset_workflow = yaml.load(
        DATASET_WORKFLOW.read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )
    triggers = dataset_workflow.get("on")
    dispatch = triggers.get("workflow_dispatch") if isinstance(triggers, dict) else None
    inputs = dispatch.get("inputs") if isinstance(dispatch, dict) else None
    if not isinstance(inputs, dict) or "gateway_request_id" not in inputs:
        raise SystemExit(
            f"{DATASET_WORKFLOW}: workflow_dispatch must declare gateway_request_id."
        )

    run_name = dataset_workflow.get("run-name")
    if not isinstance(run_name, str) or "inputs.gateway_request_id" not in run_name:
        raise SystemExit(
            f"{DATASET_WORKFLOW}: run-name must include inputs.gateway_request_id."
        )

    print(f"Validated {len(paths)} GitHub Actions workflow files.")
    return len(paths)


if __name__ == "__main__":
    validate_workflows()
