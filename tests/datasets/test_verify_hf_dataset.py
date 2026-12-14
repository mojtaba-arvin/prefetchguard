"""Tests for independently verifying a downloaded Hugging Face dataset snapshot."""

import json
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

    def test_accepts_complete_reproducible_snapshot(self):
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

    def test_rejects_modified_downloaded_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            snapshot = Path(temporary) / "dataset"
            self.build_snapshot(snapshot)
            data = snapshot / "data/train.jsonl"
            data.write_bytes(data.read_bytes() + b"{}\\n")
            result = self.run_verifier(snapshot)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("byte-size mismatch", result.stderr)


if __name__ == "__main__":
    unittest.main()
