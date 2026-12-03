import importlib
from pathlib import Path

yaml = importlib.import_module("yaml")


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_DIR = ROOT / "docs" / "operations" / "templates"
TEMPLATES = {
    "postgres-ha-deployment-qualification.yaml": "postgres-ha",
    "sqlite-target-filesystem-qualification.yaml": "sqlite-filesystem",
    "collector-capacity-qualification.yaml": "capacity",
}


def validate_template(filename: str, expected_kind: str) -> None:
    path = TEMPLATE_DIR / filename
    record = yaml.safe_load(path.read_text(encoding="utf-8"))

    assert record["schema_version"] == 1, filename
    assert record["qualification"]["status"] == "not_authorized", filename
    assert record["qualification"]["decision"] == "not_run", filename
    assert record["authorization"]["operator_approval_recorded"] is False, filename

    workload = record["workload"]
    synthetic_only = (
        workload["dataset_is_synthetic"]
        if expected_kind == "postgres-ha"
        else workload["synthetic_only"]
    )
    assert synthetic_only is True, filename
    assert all(value is False for value in record["claims"].values()), filename

    if expected_kind == "postgres-ha":
        assert len(record["repetitions"]) >= 3, filename
        assert all(case["outcome"] == "not_run" for case in record["fault_matrix"]), filename
    elif expected_kind == "sqlite-filesystem":
        assert all(value["outcome"] == "not_run" for value in record["faults"].values()), filename
        assert record["recovery"]["restored_integrity_check"] == "not_run", filename
    else:
        assert all(
            value is False if isinstance(value, bool) else value == "not_run"
            for value in record["faults"].values()
        ), filename
        assert record["runs"][0]["result"] == "not_run", filename


def validate_target_qualification_workflow() -> None:
    workflow_path = ROOT / ".github" / "workflows" / "collector-target-qualification.yml"
    workflow = yaml.load(workflow_path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)

    assert set(workflow["on"]) == {"workflow_dispatch"}, "target workflow must be manual-only"
    dispatch = workflow["on"]["workflow_dispatch"]
    assert set(dispatch["inputs"]) == {"mode", "run_label"}, "unexpected dispatch inputs"
    assert dispatch["inputs"]["mode"]["options"] == ["sqlite-recovery", "capacity"]
    assert dispatch["inputs"]["mode"]["required"] == "true"
    assert dispatch["inputs"]["run_label"]["required"] == "true"
    assert workflow["permissions"] == {"contents": "read"}, (
        "workflow permissions must stay read-only"
    )

    assert workflow["concurrency"]["group"] == "collector-target-qualification"
    assert workflow["concurrency"]["cancel-in-progress"] == "false"

    preflight = workflow["jobs"]["preflight"]
    assert preflight["runs-on"] == "ubuntu-latest"
    assert any(step.get("name") == "Reject non-main dispatches" for step in preflight["steps"])
    job = workflow["jobs"]["qualify"]
    assert job["timeout-minutes"] == "60", "target qualification must have a bounded runtime"
    assert job["needs"] == "preflight"
    assert job["if"] == "github.ref == 'refs/heads/main' && needs.preflight.result == 'success'", (
        "target workflow must be main-only"
    )
    assert job["environment"] == "collector-qualification", (
        "protected environment approval is required"
    )
    assert set(job["runs-on"]) == {
        "self-hosted",
        "linux",
        "prefetchguard-collector-qualification",
    }, "dedicated Linux runner labels are required"
    assert job["env"]["QUALIFICATION_MODE"] == "${{ inputs.mode }}"
    assert job["env"]["QUALIFICATION_RUN_LABEL"] == "${{ inputs.run_label }}"
    steps = job["steps"]
    step_names = [step.get("name", "") for step in steps]
    assert any("validate scratch volume" in name for name in step_names)
    assert any("Run target-filesystem SQLite recovery drill" in name for name in step_names)
    assert any("Run bounded Collector capacity benchmark" in name for name in step_names)
    upload = next(step for step in steps if step.get("name") == "Upload sanitized reports only")
    assert upload["with"]["path"].strip() == "qualification-artifacts/**"
    staging = next(
        step for step in steps if step.get("name") == "Write run provenance and report checksums"
    )
    assert "SHA256SUMS" in staging["run"] and "*.json" in staging["run"]
    assert ".sqlite" not in upload["with"]["path"].lower()
    rendered = workflow_path.read_text(encoding="utf-8").lower()
    assert "secrets." not in rendered, "qualification workflow must not consume secrets"
    assert "prefetchguard_qualification_root" in rendered
    assert "findmnt" in rendered and "qualification_fs_type" in rendered
    assert "persist-credentials: false" in rendered
    assert "ref: ${{ github.sha }}" in rendered
    documentation = (ROOT / "docs" / "operations" / "collector-target-qualification.md").read_text(
        encoding="utf-8"
    )
    assert "Collector target qualification through GitHub Actions" in documentation
    assert ".github/workflows/collector-target-qualification.yml" in documentation


def main() -> None:
    for filename, expected_kind in TEMPLATES.items():
        validate_template(filename, expected_kind)
        print(f"validated fail-closed qualification template: {filename}")
    validate_target_qualification_workflow()
    print("validated operator-gated collector target qualification workflow")


if __name__ == "__main__":
    main()
