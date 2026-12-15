"""Integration tests for the CI changed-path classifier CLI."""

import unittest


REPOSITORY_ROOT = __import__("os").path.dirname(
    __import__("os").path.dirname(
        __import__("os").path.dirname(__import__("os").path.abspath(__file__))
    )
)
CLASSIFIER = __import__("os").path.join(REPOSITORY_ROOT, "scripts", "classify_ci_changes.py")
UNSELECTED_FLAGS = (
    "typescript",
    "langflow_adapter",
    "llamaindex_adapter",
    "haystack_adapter",
    "schema",
    "container_hardening",
    "collector_published_image",
    "dependency_audit",
    "python_distribution",
    "full_validation",
    "unknown",
)


class ClassifierCliIntegrationTests(unittest.TestCase):
    def classify(self, changed_paths: tuple[str, ...]) -> dict[str, str]:
        import os
        import subprocess
        import sys
        import tempfile

        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = temporary_directory
            self.git(repository, "init", "-q")
            self.git(repository, "config", "user.name", "CI Routing Test")
            self.git(
                repository,
                "config",
                "user.email",
                "ci-routing-test@example.invalid",
            )
            with open(os.path.join(repository, "README.md"), "w", encoding="utf-8") as file:
                file.write("baseline\n")
            self.git(repository, "add", "README.md")
            self.git(repository, "commit", "-m", "test: create classifier fixture")
            base_sha = self.git(repository, "rev-parse", "HEAD").stdout.strip()

            for changed_path in changed_paths:
                target = os.path.join(repository, changed_path)
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(target, "w", encoding="utf-8") as file:
                    file.write("fixture\n")

            self.git(repository, "add", "--all")
            self.git(repository, "commit", "-m", "test: add classifier changes")
            head_sha = self.git(repository, "rev-parse", "HEAD").stdout.strip()

            output_file = os.path.join(repository, "github-output")
            with open(output_file, "w", encoding="utf-8"):
                pass
            environment = os.environ.copy()
            environment["GITHUB_OUTPUT"] = output_file
            subprocess.run(
                [
                    sys.executable,
                    CLASSIFIER,
                    "--base-sha",
                    base_sha,
                    "--head-sha",
                    head_sha,
                ],
                cwd=repository,
                env=environment,
                check=True,
                capture_output=True,
                text=True,
            )

            outputs: dict[str, str] = {}
            with open(output_file, encoding="utf-8") as file:
                for line in file:
                    key, separator, value = line.rstrip("\n").partition("=")
                    self.assertTrue(separator, f"invalid GitHub output line: {line!r}")
                    outputs[key] = value
            return outputs

    @staticmethod
    def git(repository: str, *arguments: str):
        import subprocess

        return subprocess.run(
            ["git", *arguments],
            cwd=repository,
            check=True,
            capture_output=True,
            text=True,
        )

    def assert_unselected(self, outputs: dict[str, str]) -> None:
        for flag in UNSELECTED_FLAGS:
            self.assertEqual(outputs[flag], "false", flag)

    def test_source_only_change_selects_python_without_docs_or_matrix(self) -> None:
        outputs = self.classify(("tests/routing/probe.py",))

        self.assertEqual(outputs["python"], "true")
        self.assertEqual(outputs["docs"], "false")
        self.assert_unselected(outputs)

    def test_mixed_python_and_docs_change_selects_both(self) -> None:
        outputs = self.classify(
            (
                "tests/routing/probe.py",
                "docs/engineering/ci-change-matrix.md",
            )
        )

        self.assertEqual(outputs["python"], "true")
        self.assertEqual(outputs["docs"], "true")
        self.assert_unselected(outputs)


if __name__ == "__main__":
    unittest.main()
