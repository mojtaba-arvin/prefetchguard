"""Tests for the allowlisted Hugging Face dataset staging pipeline."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/datasets/prepare_hf_dataset.py"
SOURCE_PATHS = (
    "benchmarks/fixtures/erp/ci.jsonl",
    "benchmarks/fixtures/erp/generate.py",
    "benchmarks/fixtures/erp/workload-record.schema.json",
    "schemas/policy/policy-document.schema.json",
    "LICENSE",
    "docs/huggingface-dataset-engineering/versioning.md",
    "docs/huggingface-dataset-engineering/schema-evolution.md",
    "docs/huggingface-dataset-engineering/data-quality-and-benchmarks.md",
    "docs/huggingface-dataset-engineering/operations-and-governance.md",
    "datasets/huggingface/dataset-version.json",
)
SOURCE_SHA = "0123456789abcdef0123456789abcdef01234567"


class DatasetStagingTests(unittest.TestCase):
    def make_source(self, root: Path) -> None:
        for relative in SOURCE_PATHS:
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)

    def run_prepare(self, root: Path, output: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--root",
                str(root),
                "--output-dir",
                str(output),
                "--source-sha",
                SOURCE_SHA,
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_builds_only_allowlisted_files_and_hash_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "source"
            output = Path(temporary) / "dataset"
            self.make_source(root)
            result = self.run_prepare(root, output)
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((output / "provenance/manifest.json").read_text())
            self.assertEqual(manifest["source"]["commit"], SOURCE_SHA)
            self.assertEqual(manifest["generation"]["count"], 9)
            self.assertEqual(len(manifest["generation"]["scenarios"]), 9)
            version = json.loads((output / "dataset-version.json").read_text())
            self.assertEqual(version["datasetVersion"], "1.0.0")
            self.assertEqual(version["schemaVersion"], "1.0.0")
            self.assertEqual(
                {
                    path.relative_to(output).as_posix()
                    for path in output.rglob("*")
                    if path.is_file()
                },
                {
                    "README.md",
                    "LICENSE",
                    "data/train.jsonl",
                    "schema/workload-record.schema.json",
                    "generation/generate.py",
                    "generation/README.md",
                    "provenance/manifest.json",
                    "docs/versioning.md",
                    "docs/schema-evolution.md",
                    "docs/data-quality-and-benchmarks.md",
                    "docs/operations-and-governance.md",
                    "dataset-version.json",
                },
            )
            for relative, metadata in manifest["files"].items():
                import hashlib

                self.assertEqual(
                    hashlib.sha256((output / relative).read_bytes()).hexdigest(),
                    metadata["sha256"],
                )

    def test_rejects_non_synthetic_fixture_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "source"
            output = Path(temporary) / "dataset"
            self.make_source(root)
            generator = root / "benchmarks/fixtures/erp/generate.py"
            source = generator.read_text()
            self.assertIn('"synthetic": True', source)
            generator.write_text(source.replace('"synthetic": True', '"synthetic": False'))
            fixture = root / "benchmarks/fixtures/erp/ci.jsonl"
            generated = subprocess.run(
                [sys.executable, str(generator), "--count", "9", "--seed", "42"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout
            fixture.write_text(generated)
            result = self.run_prepare(root, output)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("synthetic", result.stderr)


if __name__ == "__main__":
    unittest.main()
