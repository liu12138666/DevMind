from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from devmind_core.config import CONFIG_DIR_ENV, set_vault
from devmind_core.markdown import read_markdown
from devmind_core.project import (
    canonical_remote,
    rebuild_project_registry,
    register_project,
    resolve_project,
)
from devmind_core.registry import rebuild_registry
from devmind_core.session import create_session, get_session
from devmind_core.vault import initialize_vault


ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "scripts/devmind.py"


class ProjectSessionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.config_dir = self.root / "config"
        self.environment = mock.patch.dict(os.environ, {CONFIG_DIR_ENV: str(self.config_dir)})
        self.environment.start()
        self.vault = self.root / "vault"
        initialize_vault(self.vault)
        set_vault(self.vault)

    def tearDown(self) -> None:
        self.environment.stop()
        self.temporary.cleanup()

    def _git_repo(self, name: str, remote: str) -> Path:
        repo = self.root / name
        repo.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True)
        (repo / "README.md").write_text(f"# {name}\n")
        subprocess.run(["git", "-C", str(repo), "add", "README.md"], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-qm", "initial"], check=True)
        subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", remote], check=True)
        return repo

    def _case(self, project_id: str, case_id: str = "lc_create_order") -> Path:
        case = self.vault / f"cases/{case_id}.md"
        case.write_text(
            f"""---
schema: devmind.learning-case.v1
id: {case_id}
name: Create Order
project_source_id: {project_id}
source_commit: abc123
status: planned
mode: learning
scope:
  original:
    - create-order
  expanded: []
feature_evidence:
  - src/order.ts
  - src/service.ts
knowledge_ids: []
created_at: 2026-08-21T00:00:00Z
updated_at: 2026-08-21T00:00:00Z
---

# Create Order
""",
            encoding="utf-8",
        )
        rebuild_registry(self.vault, "case")
        return case

    def test_canonical_remote_normalizes_common_git_forms(self) -> None:
        self.assertEqual(
            "https://github.com/Org/Repo",
            canonical_remote("git@github.com:Org/Repo.git"),
        )
        self.assertEqual(
            "https://github.com/org/repo",
            canonical_remote("https://user:secret@GitHub.com/org/repo.git/"),
        )

    def test_moved_git_checkout_with_same_remote_reuses_project_source(self) -> None:
        first_repo = self._git_repo("first", "git@github.com:Org/Repo.git")
        first = register_project(self.vault, resolve_project(first_repo, self.vault))
        second_repo = self._git_repo("second", "https://github.com/Org/Repo.git")
        second = register_project(self.vault, resolve_project(second_repo, self.vault))
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(str(second_repo.resolve()), second["path"])
        registry = json.loads((self.vault / ".devmind/projects/registry.json").read_text())
        self.assertEqual(1, len(registry["items"]))
        (self.vault / ".devmind/projects/registry.json").unlink()
        rebuilt = rebuild_project_registry(self.vault)
        self.assertEqual([first["id"]], list(rebuilt["items"]))

    def test_session_end_pauses_active_case_and_start_offers_resume(self) -> None:
        repo = self._git_repo("project", "https://github.com/example/project.git")
        project = register_project(self.vault, resolve_project(repo, self.vault))
        case_path = self._case(project["id"])
        learning_session = create_session(
            self.vault,
            {
                "learning_case_id": "lc_create_order",
                "project_source_id": project["id"],
                "current_stage": "feature_trace",
                "current_step": "OrderService.create",
                "claude_sessions": [
                    {
                        "session_id": "claude-one",
                        "transcript_path": "/tmp/transcript.jsonl",
                        "started_at": "2026-08-21T00:00:00Z",
                        "ended_at": None,
                        "reason": None,
                    }
                ],
            },
        )
        active_metadata, _ = read_markdown(case_path)
        self.assertEqual("active", active_metadata["status"])

        end_event = {
            "cwd": str(repo),
            "session_id": "claude-one",
            "transcript_path": "/tmp/transcript.jsonl",
            "reason": "prompt_input_exit",
        }
        end_result = subprocess.run(
            [sys.executable, str(CLI), "hook", "session-end"],
            cwd=ROOT,
            input=json.dumps(end_event),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=os.environ.copy(),
            check=False,
        )
        self.assertEqual(0, end_result.returncode, end_result.stderr)
        self.assertEqual("", end_result.stdout)
        stored = get_session(self.vault, learning_session["id"])
        self.assertEqual("paused", stored["status"])
        self.assertEqual("prompt_input_exit", stored["claude_sessions"][0]["reason"])
        self.assertIsNotNone(stored["claude_sessions"][0]["ended_at"])
        paused_metadata, _ = read_markdown(case_path)
        self.assertEqual("paused", paused_metadata["status"])
        start_result = subprocess.run(
            [sys.executable, str(CLI), "hook", "session-start"],
            cwd=ROOT,
            input=json.dumps({"cwd": str(repo), "session_id": "claude-two"}),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=os.environ.copy(),
            check=False,
        )
        self.assertEqual(0, start_result.returncode, start_result.stderr)
        self.assertIn("lc_create_order", start_result.stdout)
        self.assertIn("/devmind:resume", start_result.stdout)
        self.assertIn("使用 /devmind:resume", start_result.stdout)


if __name__ == "__main__":
    unittest.main()
