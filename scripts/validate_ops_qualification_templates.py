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
        assert all(
            value["outcome"] == "not_run" for value in record["faults"].values()
        ), filename
        assert record["recovery"]["restored_integrity_check"] == "not_run", filename
    else:
        assert all(
            value is False if isinstance(value, bool) else value == "not_run"
            for value in record["faults"].values()
        ), filename
        assert record["runs"][0]["result"] == "not_run", filename


def main() -> None:
    for filename, expected_kind in TEMPLATES.items():
        validate_template(filename, expected_kind)
        print(f"validated fail-closed qualification template: {filename}")


if __name__ == "__main__":
    main()
