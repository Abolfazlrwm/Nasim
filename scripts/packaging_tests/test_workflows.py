"""Supply-chain contracts for the GitHub Actions workflows."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

WORKFLOWS = sorted((Path(__file__).resolve().parents[2] / ".github" / "workflows").glob("*.yml"))
USES = re.compile(r"uses:\s*(\S+)(.*)$", re.MULTILINE)


class WorkflowPinningTest(unittest.TestCase):
    def test_every_action_is_pinned_to_a_commit_with_its_version(self) -> None:
        # A tag can be moved or hijacked; a full commit SHA cannot.
        self.assertTrue(WORKFLOWS)
        for workflow in WORKFLOWS:
            for reference, rest in USES.findall(workflow.read_text(encoding="utf-8")):
                if reference.startswith("./"):
                    continue
                with self.subTest(workflow=workflow.name, action=reference):
                    self.assertRegex(reference, r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
                    # Dependabot keeps the SHA and this comment in step.
                    self.assertRegex(rest, r"^\s*#\s*v\d+(\.\d+){0,2}\s*$")

    def test_container_base_images_are_pinned_by_digest(self) -> None:
        dockerfile = WORKFLOWS[0].parents[2] / "packages" / "api" / "Dockerfile"
        images = re.findall(r"(?m)^FROM\s+(\S+)", dockerfile.read_text(encoding="utf-8"))
        self.assertTrue(images)
        for image in images:
            with self.subTest(image=image):
                self.assertRegex(image, r"^[\w./-]+:[\w.-]+@sha256:[0-9a-f]{64}$")

    def test_every_workflow_declares_token_permissions(self) -> None:
        for workflow in WORKFLOWS:
            with self.subTest(workflow=workflow.name):
                text = workflow.read_text(encoding="utf-8")
                self.assertRegex(text, r"(?m)^permissions:")


if __name__ == "__main__":
    unittest.main()
