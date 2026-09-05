from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "scripts/devmind.py"


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.config = self.root / "config"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def run_cli(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CLI), "--config-dir", str(self.config), *arguments],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )

    def write_json(self, name: str, value: dict) -> Path:
        path = self.root / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def test_vault_config_structure_and_id_commands(self) -> None:
        vault = self.root / "vault"
        initialized = self.run_cli("vault", "init", str(vault))
        self.assertEqual(0, initialized.returncode, initialized.stderr)
        self.assertEqual(str(vault.resolve()), json.loads(initialized.stdout)["vault_path"])

        configured = self.run_cli("config", "set-vault", str(vault), "--obsidian")
        self.assertEqual(0, configured.returncode, configured.stderr)
        self.assertTrue(json.loads(configured.stdout)["obsidian"])

        loaded = self.run_cli("config", "get")
        self.assertEqual(0, loaded.returncode, loaded.stderr)
        self.assertEqual(str(vault.resolve()), json.loads(loaded.stdout)["vault_path"])

        identifier = self.run_cli("id", "new", "ev")
        self.assertEqual(0, identifier.returncode, identifier.stderr)
        self.assertTrue(identifier.stdout.strip().startswith("ev_"))

        (vault / "knowledge/custom").mkdir()
        synced = self.run_cli("structure", "sync")
        self.assertEqual(0, synced.returncode, synced.stderr)
        self.assertIn("custom/", (vault / ".devmind/knowledge-structure.md").read_text())

    def test_missing_config_is_reported_without_traceback(self) -> None:
        result = self.run_cli("structure", "sync")
        self.assertEqual(2, result.returncode)
        self.assertIn("not configured", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_config_dir_is_accepted_after_subcommand(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(CLI),
                "config",
                "get",
                "--config-dir",
                str(self.config),
            ],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual({"configured": False}, json.loads(result.stdout))

    def test_cli_routes_project_learning_evidence_knowledge_and_validation(self) -> None:
        vault = self.root / "vault"
        self.assertEqual(0, self.run_cli("vault", "init", str(vault)).returncode)
        self.assertEqual(0, self.run_cli("config", "set-vault", str(vault)).returncode)
        project = self.root / "project"
        files = {
            "routes/items.ts": 'router.post("/items", createItem);',
            "services/item.ts": "function createItem(x) { return saveItem(x); }",
        }
        for relative, content in files.items():
            path = project / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        resolved = self.run_cli("project", "resolve", "--cwd", str(project), "--register")
        self.assertEqual(0, resolved.returncode, resolved.stderr)
        project_id = json.loads(resolved.stdout)["id"]
        analyzed = self.run_cli("project", "analyze", project_id)
        self.assertEqual(0, analyzed.returncode, analyzed.stderr)
        feature = next(
            item
            for item in json.loads(analyzed.stdout)["feature_inventory"]
            if item["status"] == "verified"
        )
        started = self.run_cli(
            "learning",
            "start",
            "--project-source-id",
            project_id,
            "--feature-id",
            feature["id"],
            "--knowledge-subject",
            "Inventory",
        )
        self.assertEqual(0, started.returncode, started.stderr)
        started_data = json.loads(started.stdout)
        case_id = started_data["case"]["id"]
        session_id = started_data["session"]["id"]
        session_knowledge_id = started_data["knowledge_document"]["id"]
        session_knowledge_path = started_data["knowledge_document"]["path"]
        self.assertIn("学习", Path(session_knowledge_path).name)
        self.assertNotIn(session_knowledge_id, Path(session_knowledge_path).name)
        self.assertEqual("engineering/Inventory", started_data["knowledge_document"]["metadata"]["category"])

        checkpoint_payload = self.write_json(
            "checkpoint.json",
            {
                "heading_path": ["条目创建流程", "服务层处理"],
                "concept": "服务层处理",
                "teaching_markdown": (
                    "服务层接收路由传入的数据，并调用持久化逻辑保存条目。它隔离了 HTTP "
                    "入口与具体数据写入，使路由不必承担业务编排职责。"
                ),
                "visible_teaching_markdown": (
                    "服务层接收路由传入的数据，并调用持久化逻辑保存条目。它隔离了 HTTP "
                    "入口与具体数据写入，使路由不必承担业务编排职责。"
                ),
                "preview_summary": "服务层隔离 HTTP 入口与持久化操作并承担业务编排。",
                "expected_revision": 0,
                "stage": "explained",
                "source_refs": [
                    {"relative_path": "services/item.ts", "symbol": "createItem"}
                ],
                "source_exposure": [
                    {
                        "relative_path": "services/item.ts",
                        "symbol": "createItem",
                        "level": "explained_only",
                        "purpose": "说明服务层职责",
                    }
                ],
            },
        )
        checkpoint = self.run_cli(
            "learning", "checkpoint", session_id, "--json", str(checkpoint_payload)
        )
        self.assertEqual(0, checkpoint.returncode, checkpoint.stderr)
        checkpoint_data = json.loads(checkpoint.stdout)
        self.assertEqual(session_knowledge_id, checkpoint_data["coverage"]["knowledge_id"])

        outline = self.run_cli("knowledge", "outline", session_knowledge_id)
        self.assertEqual(0, outline.returncode, outline.stderr)
        outline_titles = [item["title"] for item in json.loads(outline.stdout)["outline"]]
        self.assertIn("条目创建流程", outline_titles)
        self.assertIn("服务层处理", outline_titles)

        invalid_assessment_payload = self.write_json(
            "invalid-assessment.json",
            {
                "concept": "服务层处理",
                "verdict": "correct",
                "basis": "测试缺少 kind 时的错误。",
                "user_response": "用户回答。",
                "claim_checks": [],
            },
        )
        invalid_assessment = self.run_cli(
            "learning", "assess", session_id, "--json", str(invalid_assessment_payload)
        )
        self.assertEqual(2, invalid_assessment.returncode)
        self.assertIn("expected payload fields", invalid_assessment.stderr)
        self.assertIn("comprehension, application, or transfer", invalid_assessment.stderr)

        knowledge_payload = self.write_json(
            "knowledge.json",
            {
                "name": "Atomicity",
                "category": "backend/database",
                "state": "unknown",
                "confidence": "low",
                "learning_case_ids": [case_id],
            },
        )
        knowledge = self.run_cli("knowledge", "consolidate", "--json", str(knowledge_payload))
        self.assertEqual(0, knowledge.returncode, knowledge.stderr)
        knowledge_id = json.loads(knowledge.stdout)["id"]
        evidence_payload = self.write_json(
            "evidence.json",
            {
                "knowledge_id": knowledge_id,
                "learning_case_id": case_id,
                "project_source_id": project_id,
                "type": "explanation",
                "signal": "positive",
                "attribution": "user",
                "source": {"relative_path": "services/item.ts"},
                "user_demonstration": "Explained the atomic boundary.",
                "agent_assessment": "Correct.",
                "verification": "Matched source.",
            },
        )
        evidence = self.run_cli("evidence", "record", "--json", str(evidence_payload))
        self.assertEqual(0, evidence.returncode, evidence.stderr)
        query = self.run_cli("knowledge", "query", "Atomic")
        self.assertEqual(knowledge_id, json.loads(query.stdout)[0]["id"])
        validation = self.run_cli("schema", "validate", "--strict")
        self.assertEqual(0, validation.returncode, validation.stderr)
        self.assertTrue(json.loads(validation.stdout)["valid"])


if __name__ == "__main__":
    unittest.main()
