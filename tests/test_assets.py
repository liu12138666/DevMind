from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from devmind_core.assets import (
    consolidate_knowledge,
    create_case,
    get_case,
    get_evidence,
    get_knowledge,
    record_evidence,
    update_case,
)
from devmind_core.errors import DevMindError, RegistryError
from devmind_core.project import register_project, resolve_project
from devmind_core.registry import rebuild_registry
from devmind_core.vault import initialize_vault


class AssetSafetyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.vault = self.root / "vault"
        initialize_vault(self.vault)
        self.project = self.root / "project"
        for relative in ("routes/item.ts", "services/item.ts"):
            path = self.project / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("item implementation")
        self.source = register_project(self.vault, resolve_project(self.project, self.vault))
        self.case = create_case(
            self.vault,
            {
                "name": "Create Item",
                "project_source_id": self.source["id"],
                "feature_evidence": ["routes/item.ts", "services/item.ts"],
                "scope": {"original": ["create-item"], "expanded": []},
            },
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _evidence_payload(self, evidence_id: str) -> dict:
        return {
            "id": evidence_id,
            "candidate_concept": "Atomicity",
            "learning_case_id": self.case["id"],
            "project_source_id": self.source["id"],
            "type": "explanation",
            "signal": "positive",
            "attribution": "user",
            "source": {"relative_path": "services/item.ts"},
            "user_demonstration": "Explained the all-or-nothing boundary.",
            "agent_assessment": "Correct and project-grounded.",
            "verification": "Matched the service implementation.",
        }

    def test_registry_failure_never_overwrites_written_immutable_evidence(self) -> None:
        evidence_id = "ev_orphan_recovery"
        with mock.patch(
            "devmind_core.assets.upsert_registry",
            side_effect=RegistryError("injected registry failure"),
        ):
            with self.assertRaises(RegistryError):
                record_evidence(self.vault, self._evidence_payload(evidence_id))
        canonical = self.vault / f"evidence/{evidence_id}.md"
        original = canonical.read_text(encoding="utf-8")
        with self.assertRaisesRegex(DevMindError, "will not be overwritten"):
            record_evidence(self.vault, self._evidence_payload(evidence_id))
        self.assertEqual(original, canonical.read_text(encoding="utf-8"))
        rebuilt = rebuild_registry(self.vault, "evidence")
        self.assertIn(evidence_id, rebuilt["items"])

    def test_new_top_level_category_requires_explicit_approval(self) -> None:
        with self.assertRaisesRegex(DevMindError, "explicit user approval"):
            consolidate_knowledge(
                self.vault,
                {
                    "name": "Threat Modeling",
                    "category": "security/design",
                    "state": "unknown",
                    "confidence": "low",
                    "learning_case_ids": [self.case["id"]],
                },
            )
        result = consolidate_knowledge(
            self.vault,
            {
                "name": "Threat Modeling",
                "category": "security/design",
                "approve_top_level": True,
                "state": "unknown",
                "confidence": "low",
                "learning_case_ids": [self.case["id"]],
            },
        )
        self.assertTrue((self.vault / result["path"]).is_file())

    def test_exposed_requires_real_evidence(self) -> None:
        with self.assertRaisesRegex(DevMindError, "exposed requires"):
            consolidate_knowledge(
                self.vault,
                {
                    "name": "Atomicity",
                    "category": "backend/database",
                    "state": "exposed",
                    "confidence": "low",
                    "learning_case_ids": [self.case["id"]],
                },
            )

    def test_unverified_agent_text_cannot_replace_my_mental_model(self) -> None:
        with self.assertRaisesRegex(DevMindError, "verified user-derived"):
            consolidate_knowledge(
                self.vault,
                {
                    "name": "Atomicity",
                    "category": "backend/database",
                    "state": "unknown",
                    "confidence": "low",
                    "learning_case_ids": [self.case["id"]],
                    "mental_model": "Agent-authored summary.",
                },
            )

    def test_human_readable_markdown_uses_chinese_sections(self) -> None:
        case_body = get_case(self.vault, self.case["id"])["body"]
        for heading in (
            "学习目标",
            "低分辨率功能图",
            "已验证功能链路",
            "重要文件与符号",
            "关键工程决策",
            "已学知识",
            "我的重建",
            "实践",
            "待补缺口",
            "证据链接",
        ):
            self.assertIn(f"## {heading}", case_body)

        evidence = record_evidence(
            self.vault,
            {
                "candidate_concept": "原子性",
                "learning_case_id": self.case["id"],
                "project_source_id": self.source["id"],
                "type": "explanation",
                "signal": "positive",
                "attribution": "user",
                "source": {"relative_path": "services/item.ts"},
                "context": "基于当前功能链路的诊断互动。",
                "user_demonstration": "用户说明了操作必须全部成功或全部回滚。",
                "agent_assessment": "解释与项目实现一致。",
                "verification": "已对照服务层代码验证。",
            },
        )
        evidence_body = get_evidence(self.vault, evidence["id"])["body"]
        for heading in ("学习上下文", "用户表现", "助手评估", "验证方式"):
            self.assertIn(f"## {heading}", evidence_body)

        knowledge = consolidate_knowledge(
            self.vault,
            {
                "name": "原子性",
                "aliases": ["Atomicity"],
                "category": "backend/database",
                "state": "unknown",
                "confidence": "low",
                "learning_case_ids": [self.case["id"]],
                "core_knowledge": "原子性要求一组操作全部成功或全部失败。",
            },
        )
        knowledge_body = get_knowledge(self.vault, knowledge["id"])["body"]
        for heading in (
            "我的心智模型",
            "核心知识",
            "工程应用",
            "知识关联",
            "学习来源",
            "学习状态",
            "待补缺口",
        ):
            self.assertIn(f"## {heading}", knowledge_body)
        self.assertIn("未知 · 低置信度", knowledge_body)

    def test_updating_legacy_english_section_migrates_its_heading(self) -> None:
        path = self.vault / self.case["path"]
        legacy = path.read_text(encoding="utf-8").replace("## 学习目标", "## Goal")
        path.write_text(legacy, encoding="utf-8")
        update_case(self.vault, self.case["id"], {"sections": {"Goal": "理解创建流程"}})
        migrated = get_case(self.vault, self.case["id"])["body"]
        self.assertIn("## 学习目标\n理解创建流程", migrated)
        self.assertNotIn("## Goal", migrated)


if __name__ == "__main__":
    unittest.main()
