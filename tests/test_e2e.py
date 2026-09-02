from __future__ import annotations

import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from devmind_core.analysis import analyze_project, index_path
from devmind_core.assets import (
    consolidate_knowledge,
    get_case,
    get_knowledge,
    record_evidence,
    update_case,
    upsert_knowledge_section,
)
from devmind_core.config import CONFIG_DIR_ENV, set_vault
from devmind_core.errors import DevMindError
from devmind_core.hooks import session_end, session_start
from devmind_core.learning_state import record_coverage
from devmind_core.project import register_project, resolve_project
from devmind_core.registry import rebuild_all
from devmind_core.session import get_session, resume_session
from devmind_core.vault import initialize_vault
from devmind_core.validation import validate_vault
from devmind_core.workflow import complete_learning_case, start_learning_case


class V1EndToEndTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.config_dir = self.root / "config"
        self.environment = mock.patch.dict(os.environ, {CONFIG_DIR_ENV: str(self.config_dir)})
        self.environment.start()
        self.vault = self.root / "DevMindVault"
        initialize_vault(self.vault)
        set_vault(self.vault, obsidian=False)

    def tearDown(self) -> None:
        self.environment.stop()
        self.temporary.cleanup()

    def _project(self, name: str, resource: str) -> tuple[Path, dict, dict]:
        root = self.root / name
        files = {
            "package.json": '{"dependencies":{"express":"latest","react":"latest","postgres":"latest"}}',
            f"server/routes/{resource}s.ts": f'router.post("/{resource}s", create{resource.title()});\n',
            f"server/services/{resource}-service.ts": (
                f"export function create{resource.title()}(input) {{ return db.transaction(() => save{resource.title()}(input)); }}\n"
            ),
            f"server/db/{resource}-model.ts": f"export const {resource}s = table('{resource}s');\n",
            f"web/pages/{resource}s.tsx": f"export const submit = x => fetch('/{resource}s', {{method: 'POST'}});\n",
            f"tests/{resource}s.test.ts": f"test('POST /{resource}s', () => {{}});\n",
        }
        for relative, content in files.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        source = register_project(self.vault, resolve_project(root, self.vault))
        index = analyze_project(self.vault, source["id"])
        feature = next(item for item in index["feature_inventory"] if item["status"] == "verified")
        return root, source, feature

    def _evidence(
        self,
        *,
        knowledge_id: str,
        case_id: str,
        project_id: str,
        relative_path: str,
        evidence_type: str,
        signal: str,
        demonstration: str,
        attribution: str = "user",
    ) -> str:
        result = record_evidence(
            self.vault,
            {
                "knowledge_id": knowledge_id,
                "learning_case_id": case_id,
                "project_source_id": project_id,
                "type": evidence_type,
                "signal": signal,
                "attribution": attribution,
                "source": {"relative_path": relative_path},
                "context": "Project-grounded diagnostic interaction",
                "user_demonstration": demonstration,
                "agent_assessment": "Verified against the selected feature flow.",
                "verification": "User reasoning matched code and the fixture test.",
            },
        )
        return result["id"]

    def test_complete_v1_learning_pause_resume_and_cross_project_reuse(self) -> None:
        project_one, source_one, feature_one = self._project("shop", "order")
        learning_one = start_learning_case(
            self.vault,
            source_one["id"],
            feature_one["id"],
            claude_session_id="claude-day-one",
            transcript_path="/tmp/day-one.jsonl",
        )
        case_one = learning_one["case"]["id"]
        session_one = learning_one["session"]["id"]
        session_knowledge_one = learning_one["knowledge_document"]["id"]

        prerequisite = consolidate_knowledge(
            self.vault,
            {
                "name": "Atomicity",
                "category": "fundamentals/data",
                "state": "unknown",
                "confidence": "low",
                "learning_case_ids": [case_one],
                "core_knowledge": "Atomicity means a grouped operation has no observable partial result.",
            },
        )
        prerequisite_explanation = self._evidence(
            knowledge_id=prerequisite["id"],
            case_id=case_one,
            project_id=source_one["id"],
            relative_path="server/services/order-service.ts",
            evidence_type="explanation",
            signal="positive",
            demonstration="Explained all-or-nothing behavior before tracing the transaction API.",
        )
        prerequisite_diagnosis = self._evidence(
            knowledge_id=prerequisite["id"],
            case_id=case_one,
            project_id=source_one["id"],
            relative_path="server/db/order-model.ts",
            evidence_type="diagnosis",
            signal="positive",
            demonstration="Identified a partial-result failure and the minimum prerequisite needed.",
        )
        consolidate_knowledge(
            self.vault,
            {
                "name": "Atomicity",
                "category": "fundamentals/data",
                "state": "understanding",
                "confidence": "medium",
                "evidence_ids": [prerequisite_explanation, prerequisite_diagnosis],
                "learning_case_ids": [case_one],
                "mental_model": "A grouped operation either becomes fully visible or has no partial result.",
                "mental_model_verified": True,
            },
        )

        knowledge = consolidate_knowledge(
            self.vault,
            {
                "name": "Database Transaction",
                "aliases": ["Transaction"],
                "category": "backend/database",
                "state": "unknown",
                "confidence": "low",
                "learning_case_ids": [case_one],
                "core_knowledge": "A transaction defines an atomic boundary for related writes.",
                "relations": {"prerequisites": [prerequisite["id"]], "related": []},
            },
        )
        knowledge_id = knowledge["id"]
        explanation = self._evidence(
            knowledge_id=knowledge_id,
            case_id=case_one,
            project_id=source_one["id"],
            relative_path="server/services/order-service.ts",
            evidence_type="explanation",
            signal="positive",
            demonstration="Explained why order writes must commit or roll back together.",
        )
        prediction = self._evidence(
            knowledge_id=knowledge_id,
            case_id=case_one,
            project_id=source_one["id"],
            relative_path="server/db/order-model.ts",
            evidence_type="prediction",
            signal="positive",
            demonstration="Predicted partial persistence if the boundary is removed.",
        )
        understood = consolidate_knowledge(
            self.vault,
            {
                "name": "Transaction",
                "aliases": ["Database Transaction"],
                "category": "backend/database",
                "state": "understanding",
                "confidence": "medium",
                "evidence_ids": [explanation, prediction],
                "learning_case_ids": [case_one],
                "mental_model": "Related writes form one all-or-nothing business boundary.",
                "mental_model_verified": True,
            },
        )
        self.assertTrue(understood["reused"])
        self.assertEqual(knowledge_id, understood["id"])
        self.assertEqual("Database Transaction", understood["metadata"]["name"])
        self.assertIn("Transaction", understood["metadata"]["aliases"])

        with self.assertRaisesRegex(DevMindError, "AI-authored"):
            self._evidence(
                knowledge_id=knowledge_id,
                case_id=case_one,
                project_id=source_one["id"],
                relative_path="server/services/order-service.ts",
                evidence_type="practice",
                signal="positive",
                attribution="ai",
                demonstration="AI wrote the implementation.",
            )
        with self.assertRaisesRegex(DevMindError, "silence"):
            record_evidence(
                self.vault,
                {
                    "event": "silence",
                    "type": "diagnosis",
                    "signal": "uncertainty",
                    "learning_case_id": case_one,
                    "project_source_id": source_one["id"],
                },
            )

        practice = self._evidence(
            knowledge_id=knowledge_id,
            case_id=case_one,
            project_id=source_one["id"],
            relative_path="server/services/order-service.ts",
            evidence_type="practice",
            signal="strong_positive",
            demonstration="User placed the transaction boundary and explained the failure path.",
        )
        reconstruction_evidence = self._evidence(
            knowledge_id=knowledge_id,
            case_id=case_one,
            project_id=source_one["id"],
            relative_path="server/routes/orders.ts",
            evidence_type="reconstruction",
            signal="positive",
            demonstration="Reconstructed UI → route → service → transaction → persistence without viewing code.",
        )
        consolidate_knowledge(
            self.vault,
            {
                "name": "Database Transaction",
                "category": "backend/database",
                "state": "applying",
                "confidence": "medium",
                "evidence_ids": [practice, reconstruction_evidence],
                "learning_case_ids": [case_one],
            },
        )
        with self.assertRaisesRegex(DevMindError, "at least two projects"):
            consolidate_knowledge(
                self.vault,
                {
                    "name": "Database Transaction",
                    "category": "backend/database",
                    "state": "mastered",
                    "confidence": "high",
                },
            )

        session_end(
            {
                "cwd": str(project_one),
                "session_id": "claude-day-one",
                "transcript_path": "/tmp/day-one.jsonl",
                "reason": "prompt_input_exit",
            }
        )
        self.assertEqual("paused", get_session(self.vault, session_one)["status"])
        self.assertIn("/devmind:resume", session_start({"cwd": str(project_one)}))
        resume_session(
            self.vault,
            session_one,
            claude_session_id="claude-day-two",
            transcript_path="/tmp/day-two.jsonl",
        )
        self.assertEqual(2, len(get_session(self.vault, session_one)["claude_sessions"]))
        upsert_knowledge_section(
            self.vault,
            session_knowledge_one,
            learning_session_id=session_one,
            heading_path=["订单写入流程", "数据库事务"],
            content="订单服务使用数据库事务把相关写入约束在同一个原子边界内。",
        )
        record_coverage(
            self.vault,
            session_one,
            {
                "concept": "Database Transaction",
                "knowledge_id": session_knowledge_one,
                "stage": "practiced",
                "heading_path": ["订单写入流程", "数据库事务"],
                "taught_summary": "事务为相关写入定义原子边界，失败时避免暴露部分结果。",
                "source_refs": [{"relative_path": "server/services/order-service.ts"}],
                "assessment": {
                    "result": "correct",
                    "basis": "用户完成了边界实践并独立重建了功能链路。",
                    "evidence_ids": [],
                },
            },
        )
        complete_learning_case(
            self.vault,
            session_one,
            reconstruction="UI submits the order, the API calls the service, and the service commits model writes atomically.",
            practice="Completed by the user and verified by tests.",
        )
        self.assertEqual("completed", get_case(self.vault, case_one)["metadata"]["status"])
        with self.assertRaisesRegex(DevMindError, "invalid Learning Case transition"):
            update_case(self.vault, case_one, {"status": "active"})

        project_two, source_two, feature_two = self._project("billing", "payment")
        learning_two = start_learning_case(self.vault, source_two["id"], feature_two["id"])
        case_two = learning_two["case"]["id"]
        historical = get_knowledge(self.vault, knowledge_id)
        self.assertEqual("applying", historical["metadata"]["state"])
        transfer = self._evidence(
            knowledge_id=knowledge_id,
            case_id=case_two,
            project_id=source_two["id"],
            relative_path="server/services/payment-service.ts",
            evidence_type="transfer",
            signal="strong_positive",
            demonstration="Transferred the transaction boundary to an unfamiliar payment flow.",
        )
        mastered = consolidate_knowledge(
            self.vault,
            {
                "name": "Database Transaction",
                "category": "backend/database",
                "state": "mastered",
                "confidence": "high",
                "evidence_ids": [transfer],
                "learning_case_ids": [case_two],
            },
        )
        self.assertTrue(mastered["reused"])
        self.assertEqual(knowledge_id, mastered["id"])

        for registry_name in ("knowledge", "case", "evidence"):
            (self.vault / f".devmind/{registry_name}-registry.json").unlink()
        rebuilt = rebuild_all(self.vault)
        self.assertEqual(4, len(rebuilt["knowledge"]["items"]))
        self.assertEqual(2, len(rebuilt["case"]["items"]))
        self.assertEqual(7, len(rebuilt["evidence"]["items"]))
        self.assertEqual("mastered", get_knowledge(self.vault, knowledge_id)["metadata"]["state"])

        first_index_path = index_path(self.vault, source_one["id"])
        first_index_path.unlink()
        rebuilt_index = analyze_project(self.vault, source_one["id"])
        self.assertTrue(first_index_path.is_file())
        self.assertFalse(list((self.vault / "knowledge").rglob("index.json")))
        self.assertEqual(feature_one["id"], next(
            item["id"] for item in rebuilt_index["feature_inventory"] if item["status"] == "verified"
        ))

        report = validate_vault(self.vault)
        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(
            {"knowledge": 4, "cases": 2, "evidence": 7, "projects": 2},
            {key: report["counts"][key] for key in ("knowledge", "cases", "evidence", "projects")},
        )

        for directory in ("knowledge", "cases", "evidence"):
            for path in (self.vault / directory).rglob("*.md"):
                text = path.read_text(encoding="utf-8")
                self.assertTrue(text.startswith("---\n"), path)
                self.assertIn("\n---\n", text, path)
                for target in re.findall(r"\[\[([^\]|#]+)", text):
                    self.assertTrue(list(self.vault.rglob(f"{target}.md")), (path, target))


if __name__ == "__main__":
    unittest.main()
