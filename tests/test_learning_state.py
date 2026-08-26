from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from devmind_core.analysis import analyze_project
from devmind_core.assets import consolidate_knowledge, get_case
from devmind_core.errors import DevMindError
from devmind_core.learning_state import (
    check_question,
    record_assessment,
    record_coverage,
    record_source_exposure,
    resume_context,
)
from devmind_core.project import register_project, resolve_project
from devmind_core.vault import initialize_vault
from devmind_core.workflow import complete_learning_case, start_learning_case


class LearningStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.vault = self.root / "vault"
        initialize_vault(self.vault)
        self.project = self.root / "project"
        for relative, content in {
            "routes/items.ts": 'router.post("/items", createItem);',
            "services/item.ts": "function createItem(x) { return saveItem(x); }",
        }.items():
            path = self.project / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        source = register_project(self.vault, resolve_project(self.project, self.vault))
        feature = next(
            item
            for item in analyze_project(self.vault, source["id"])["feature_inventory"]
            if item["status"] == "verified"
        )
        started = start_learning_case(self.vault, source["id"], feature["id"])
        self.case_id = started["case"]["id"]
        self.session_id = started["session"]["id"]
        self.knowledge = consolidate_knowledge(
            self.vault,
            {
                "name": "服务边界",
                "category": "backend/architecture",
                "state": "unknown",
                "confidence": "low",
                "learning_case_ids": [self.case_id],
                "core_knowledge": "服务边界把请求编排与数据写入职责分开。",
            },
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _coverage(self, stage: str = "explained", assessment: dict | None = None) -> None:
        record_coverage(
            self.vault,
            self.session_id,
            {
                "concept": "服务边界",
                "knowledge_id": self.knowledge["id"],
                "stage": stage,
                "taught_summary": "路由接收请求，服务层负责业务编排并调用持久化逻辑。",
                "source_refs": [{"relative_path": "services/item.ts"}],
                **({"assessment": assessment} if assessment is not None else {}),
            },
        )

    def test_question_gate_and_source_backed_assessment(self) -> None:
        record_coverage(
            self.vault,
            self.session_id,
            {
                "concept": "服务边界",
                "knowledge_id": self.knowledge["id"],
                "stage": "introduced",
            },
        )
        blocked = check_question(
            self.vault,
            self.session_id,
            {"kind": "comprehension", "concepts": ["服务边界"]},
        )
        self.assertFalse(blocked["allowed"])
        pretest = check_question(
            self.vault,
            self.session_id,
            {"kind": "pretest", "concepts": ["尚未学习的概念"]},
        )
        self.assertTrue(pretest["allowed"])
        self.assertFalse(pretest["negative_evidence_allowed"])

        self._coverage()
        self.assertTrue(
            check_question(
                self.vault,
                self.session_id,
                {"kind": "application", "concepts": ["服务边界"]},
            )["allowed"]
        )
        with self.assertRaisesRegex(DevMindError, "source reference"):
            record_assessment(
                self.vault,
                self.session_id,
                {
                    "concept": "服务边界",
                    "kind": "application",
                    "verdict": "correct",
                    "basis": "回答符合实现。",
                    "user_response": "应由服务层编排。",
                    "claim_checks": [
                        {
                            "claim": "服务层负责编排",
                            "verdict": "correct",
                            "basis": "与调用关系一致。",
                            "source_refs": [],
                        }
                    ],
                },
            )
        assessed = record_assessment(
            self.vault,
            self.session_id,
            {
                "concept": "服务边界",
                "kind": "application",
                "verdict": "correct",
                "basis": "回答与真实调用关系一致。",
                "user_response": "应由服务层编排，再调用数据写入。",
                "claim_checks": [
                    {
                        "claim": "服务层负责编排",
                        "verdict": "correct",
                        "basis": "函数在服务文件中调用持久化函数。",
                        "source_refs": [{"relative_path": "services/item.ts"}],
                    }
                ],
            },
        )
        self.assertEqual("practiced", assessed["coverage"]["stage"])
        self.assertTrue(
            check_question(
                self.vault,
                self.session_id,
                {"kind": "transfer", "concepts": ["服务边界"]},
            )["allowed"]
        )

    def test_source_exposure_has_explicit_levels_and_hard_excerpt_limit(self) -> None:
        record_source_exposure(
            self.vault,
            self.session_id,
            {
                "relative_path": "services/item.ts",
                "symbol": "createItem",
                "level": "agent_inspected",
            },
        )
        with self.assertRaisesRegex(DevMindError, "100 lines"):
            record_source_exposure(
                self.vault,
                self.session_id,
                {
                    "relative_path": "services/item.ts",
                    "symbol": "createItem",
                    "level": "excerpt_shown",
                    "line_count": 101,
                },
            )
        result = record_source_exposure(
            self.vault,
            self.session_id,
            {
                "relative_path": "services/item.ts",
                "symbol": "createItem",
                "level": "excerpt_shown",
                "line_count": 1,
                "purpose": "说明服务到持久化的调用关系",
            },
        )
        self.assertEqual("excerpt_shown", result["source_exposure"]["level"])

    def test_completion_persists_coverage_and_requires_explicit_unassessed_gap(self) -> None:
        self._coverage(
            assessment={
                "result": "unassessed",
                "basis": "本次只完成机制讲解，尚未安排独立应用题。",
                "evidence_ids": [],
            }
        )
        with self.assertRaisesRegex(DevMindError, "Open Gaps"):
            complete_learning_case(
                self.vault,
                self.session_id,
                reconstruction="请求进入路由后由服务层编排写入。",
                practice="",
                practice_skipped_reason="本次未实践。",
            )
        complete_learning_case(
            self.vault,
            self.session_id,
            reconstruction="请求进入路由后由服务层编排写入。",
            practice="",
            open_gaps="服务边界：尚未完成独立应用验证。",
            practice_skipped_reason="本次未实践，已记录为待补缺口。",
        )
        case = get_case(self.vault, self.case_id)
        self.assertIn("## 学习覆盖与掌握情况", case["body"])
        self.assertIn("尚未安排独立应用题", case["body"])
        context = resume_context(self.vault, self.session_id)
        self.assertTrue(context["resume_allowed"])
        self.assertEqual("服务边界", context["coverage_ledger"][0]["concept"])


if __name__ == "__main__":
    unittest.main()
