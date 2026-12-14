"""Tests for independently verifying a downloaded Hugging Face dataset snapshot."""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PREPARE = ROOT / "scripts/datasets/prepare_hf_dataset.py"
VERIFY = ROOT / "scripts/datasets/verify_hf_dataset.py"
SOURCE_SHA = "0123456789abcdef0123456789abcdef01234567"


class HuggingFaceReadbackTests(unittest.TestCase):
    def build_snapshot(self, output: Path) -> None:
        subprocess.run(
            [
                sys.executable,
                str(PREPARE),
                "--root",
                str(ROOT),
                "--output-dir",
                str(output),
                "--source-sha",
                SOURCE_SHA,
            ],
            check=True,
            capture_output=True,
            text=True,
        )

    def run_verifier(self, snapshot: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(VERIFY), "--dataset-dir", str(snapshot)],
            check=False,
            capture_output=True,
            text=True,
        )

    @staticmethod
    def refresh_manifest_entry(snapshot: Path, relative: str) -> None:
        manifest_path = snapshot / "provenance/manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        path = snapshot / relative
        manifest["files"][relative] = {
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")

    def test_accepts_complete_reproducible_snapshot_and_reports_distributions(self):
        with tempfile.TemporaryDirectory() as temporary:
            snapshot = Path(temporary) / "dataset"
            self.build_snapshot(snapshot)
            result = self.run_verifier(snapshot)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["records"], 9)
            self.assertEqual(report["sourceCommit"], SOURCE_SHA)
            self.assertTrue(report["reproducible"])
            self.assertEqual(len(report["scenarios"]), 9)
            self.assertEqual(report["uniqueEntityIds"], 9)
            self.assertEqual(report["uniqueCandidateIds"], 9)
            self.assertEqual(report["uniqueDecisionIds"], 9)
            self.assertEqual(report["decisions"], {"allow": 5, "deny": 4})

    def test_rejects_modified_downloaded_data_by_manifest_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            snapshot = Path(temporary) / "dataset"
            self.build_snapshot(snapshot)
            data = snapshot / "data/train.jsonl"
            data.write_bytes(data.read_bytes() + b"{}\n")
            result = self.run_verifier(snapshot)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("byte-size mismatch", result.stderr)


    def test_restores_verified_snapshot_from_immutable_local_backup(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            snapshot = root / "snapshot"
            backup = root / "verified-backup"
            self.build_snapshot(snapshot)
            shutil.copytree(snapshot, backup)
            (snapshot / "data/train.jsonl").write_text("corrupted\\n")
            shutil.rmtree(snapshot)
            shutil.copytree(backup, snapshot)
            result = self.run_verifier(snapshot)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_rejects_scenario_outcome_contradiction_even_with_updated_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            snapshot = Path(temporary) / "dataset"
            self.build_snapshot(snapshot)
            data = snapshot / "data/train.jsonl"
            records = [json.loads(line) for line in data.read_text().splitlines()]
            records[0]["expected"]["outcomeStatus"] = "miss"
            serialized = (
                json.dumps(row, separators=(",", ":"), sort_keys=True) + "\n"
                for row in records
            )
            data.write_text("".join(serialized))
            self.refresh_manifest_entry(snapshot, "data/train.jsonl")
            result = self.run_verifier(snapshot)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("scenario invariant mismatch", result.stderr)


if __name__ == "__main__":
    unittest.main()
