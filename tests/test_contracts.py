from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


class SkillContractTests(unittest.TestCase):
    def skill(self, name: str) -> str:
        return (ROOT / f"skills/{name}/SKILL.md").read_text(encoding="utf-8")

    def test_initial_probe_is_project_grounded_and_capped_at_five(self) -> None:
        diagnose = self.skill("diagnose").casefold()
        self.assertIn("project-grounded", diagnose)
        self.assertRegex(diagnose, r"never more than 5|max 5")
        self.assertIn("how good are you", diagnose)
        self.assertIn("self-report context only", diagnose)
        self.assertIn("must never create ability evidence", diagnose)

    def test_silence_and_ai_authorship_are_not_ability_evidence(self) -> None:
        evidence = self.skill("evidence-capture").casefold()
        practice = self.skill("practice").casefold()
        self.assertIn("silence", evidence)
        self.assertIn("ai-authored", evidence)
        self.assertIn("not applying evidence for the user", practice)

    def test_documented_only_features_remain_unverified(self) -> None:
        discovery = self.skill("feature-discover").casefold()
        self.assertIn("documented_unverified", discovery)
        self.assertIn("all features", discovery)
        self.assertIn("evidence", discovery)

    def test_out_of_baseline_question_is_answered_before_scope_prompt(self) -> None:
        branch = self.skill("learning-branch").casefold()
        answer = branch.index("answer the immediate question first")
        ask = branch.index("ask whether to formally learn it")
        self.assertLess(answer, ask)
        self.assertIn("never change `scope.expanded` before the user agrees", branch)

    def test_setup_and_consolidation_route_mutations_through_core(self) -> None:
        self.assertIn("schema validate --strict", self.skill("setup"))
        self.assertIn("learning checkpoint", self.skill("consolidate"))
        self.assertIn("legacy standalone concept nodes", self.skill("consolidate"))
        self.assertIn("mental_model_verified", self.skill("consolidate"))

    def test_setup_requires_explicit_vault_path_and_forbids_discovery(self) -> None:
        setup = self.skill("setup")
        learn = self.skill("learn")
        for text in (setup, learn):
            normalized = text.casefold()
            self.assertIn("provide the vault path explicitly", normalized)
            self.assertIn("search the filesystem", normalized)
        normalized_setup = setup.casefold()
        self.assertIn("do not run any vault initialization or adoption command before the user supplies the path", normalized_setup)
        self.assertIn("no alternative path may be searched automatically", normalized_setup)
        self.assertIn("config get", normalized_setup)

    def test_system_plan_depth_prerequisite_and_recall_contracts(self) -> None:
        plan = self.skill("learning-plan").casefold()
        guide = self.skill("learning-guide").casefold()
        prerequisite = self.skill("prerequisite").casefold()
        recall = self.skill("recall").casefold()
        for dimension in ("domain", "architecture", "data", "security", "ai engineering"):
            self.assertIn(dimension, plan)
        self.assertIn("smallest practical set", plan)
        self.assertIn("l0–l4", guide)
        self.assertIn("modern full-stack engineer baseline", guide)
        self.assertIn("minimum viable prerequisite knowledge", prerequisite)
        self.assertIn("minimum depth needed", prerequisite)
        self.assertIn("at most one transfer question", recall)

    def test_every_skill_requires_simplified_chinese_user_responses(self) -> None:
        skill_files = sorted((ROOT / "skills").glob("*/SKILL.md"))
        self.assertTrue(skill_files)
        for skill_file in skill_files:
            with self.subTest(skill=skill_file.parent.name):
                text = skill_file.read_text(encoding="utf-8")
                self.assertIn("所有面向用户的自然语言回复必须使用简体中文", text)
                self.assertIn("代码、命令、路径、标识符、数据字段", text)

    def test_every_skill_uses_shared_note_and_question_style(self) -> None:
        skill_files = sorted((ROOT / "skills").glob("*/SKILL.md"))
        for skill_file in skill_files:
            with self.subTest(skill=skill_file.parent.name):
                text = skill_file.read_text(encoding="utf-8")
                self.assertIn("references/interaction-style.md", text)
        policy = (ROOT / "references/interaction-style.md").read_text(encoding="utf-8")
        self.assertIn("所有写入 Vault 的人类可读内容必须使用简体中文", policy)
        self.assertIn("Transformer 模型", policy)
        self.assertIn("a，a，acd", policy)
        self.assertIn("可多选", policy)
        self.assertIn("自由回答", policy)

    def test_primary_learning_choice_uses_letter_options(self) -> None:
        learn = self.skill("learn")
        self.assertIn("a. 系统学习整个项目", learn)
        self.assertIn("b. 学习项目的一部分", learn)

    def test_code_reading_is_not_misrepresented_as_user_exposure(self) -> None:
        policy = (ROOT / "references/interaction-style.md").read_text(encoding="utf-8")
        trace = self.skill("feature-trace").casefold()
        guide = self.skill("learning-guide").casefold()
        self.assertIn("不代表用户看过任何代码", policy)
        self.assertIn("不能说“你已经看到了核心代码”", policy)
        self.assertIn("代码展示是按需步骤", policy)
        self.assertIn("若文字解释、流程图或已有上下文已经足够，就不展示代码", policy)
        self.assertIn("单个代码块不得超过 100 行", policy)
        self.assertIn("伪代码", policy)
        self.assertIn("agent-only inspection", trace)
        self.assertIn("code display is optional", trace)
        self.assertIn("at or below 100 lines", trace)
        self.assertIn("agent tool reads do not mean the user saw the code", guide)

    def test_comprehension_checks_have_plausible_distractors_without_answer_hints(self) -> None:
        policy = (ROOT / "references/interaction-style.md").read_text(encoding="utf-8")
        diagnose = self.skill("diagnose").casefold()
        evidence = self.skill("evidence-capture").casefold()
        self.assertIn("所有干扰项都要在当前项目语境中具有表面合理性", policy)
        self.assertIn("正确答案的位置应在题组中打散", policy)
        self.assertIn("请直接回复选项。", policy)
        self.assertIn("请回复选项，并用 1–2 句话说明判断依据。", policy)
        self.assertIn("回复要求必须与 Evidence 目标一致", policy)
        self.assertIn("不能单独形成正向能力 Evidence", policy)
        self.assertNotIn("请直接回复，例如", policy)
        self.assertIn("plausible in the current project", diagnose)
        self.assertIn("never append a sample response", diagnose)
        self.assertIn("match the response instruction to the evidence goal", diagnose)
        self.assertIn("selected a multiple-choice letter", evidence)

    def test_plugin_description_is_chinese_localized(self) -> None:
        manifest = (ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8")
        self.assertIn("所有交互均使用简体中文", manifest)

    def test_incremental_coverage_question_gate_and_source_backed_grading_contracts(self) -> None:
        policy = (ROOT / "references/interaction-style.md").read_text(encoding="utf-8")
        guide = self.skill("learning-guide")
        resume = self.skill("resume")
        for command in ("learning checkpoint", "learning question-check", "learning assess"):
            self.assertIn(command, policy)
        self.assertIn("introduced → explained → practiced → verified", policy)
        self.assertIn("答错不得形成负向 Evidence", policy)
        self.assertIn("correct`（正确）", policy)
        self.assertIn("不能只凭措辞流畅或迎合用户意图判定", policy)
        self.assertIn("learning question-check", guide)
        self.assertIn("claim-by-claim source checks", guide)
        self.assertIn("learning resume-context", resume)
        self.assertIn("raw transcript is provenance, not canonical state", resume)

    def test_one_session_one_semantic_knowledge_document_contract(self) -> None:
        policy = (ROOT / "references/interaction-style.md").read_text(encoding="utf-8")
        learn = self.skill("learn")
        guide = self.skill("learning-guide")
        consolidate = self.skill("consolidate")
        schema = (ROOT / "schemas/knowledge-node.md").read_text(encoding="utf-8")
        self.assertIn("主主题 Knowledge 文件", policy)
        self.assertIn("不要为每个知识点新建文件", policy)
        self.assertIn("--knowledge-title", learn)
        self.assertIn("one primary Knowledge file", learn)
        self.assertIn("semantic Chinese heading path", guide)
        self.assertIn("Do not create a new Knowledge file for each concept", guide)
        self.assertIn("related_gap", guide)
        self.assertIn("Do not create one file per concept", consolidate)
        self.assertIn("document_kind: learning_topic", schema)
        for forbidden in ("第一次交互", "用户问题", "AI 回答", "知识点 1", "Section 1"):
            self.assertIn(forbidden, policy)

    def test_complete_teaching_blocks_self_contained_questions_and_subject_routing(self) -> None:
        policy = (ROOT / "references/interaction-style.md").read_text(encoding="utf-8")
        guide = self.skill("learning-guide")
        learn = self.skill("learn")
        for token in (
            "teaching_markdown",
            "preview_summary",
            "block_id",
            "expected_content_hash",
            "expected_revision",
            "visible_teaching_markdown",
        ):
            self.assertIn(token, guide)
        self.assertIn("不得重新压缩为简写笔记", policy)
        self.assertIn("visible_teaching_markdown", policy)
        self.assertIn("原子教学单元", policy)
        self.assertIn("完整输出教学正文", policy)
        self.assertIn("每个独立机制", policy)
        self.assertIn("never leave a numbered heading", guide.casefold())
        self.assertIn("persisted coverage only", guide.casefold())
        self.assertIn("不得要求用户自行打开某个文件", policy)
        self.assertIn("条件变化、边界分析、调试推理、修改影响、近场迁移或方案比较", policy)
        self.assertIn("不创建独立“源码索引”章节", policy)
        self.assertIn("--knowledge-subject", learn)
        self.assertIn("knowledge/engineering/<项目主体>/", learn)

    def test_required_core_errors_are_retried_instead_of_abandoned(self) -> None:
        learn = self.skill("learn")
        guide = self.skill("learning-guide")
        self.assertIn("correct the payload, and retry", learn)
        self.assertIn("repair the payload", guide)
        self.assertIn("never report a successful record after an error", guide)

    def test_background_writing_is_analysis_only(self) -> None:
        analysis = (ROOT / "docs/12-background-knowledge-writing-analysis.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("当前版本不实现异步 Agent、队列或", analysis)
        self.assertIn("持久化事件队列 + 单写者", analysis)
        self.assertIn("不推荐作为规范写入器", analysis)
        self.assertIn("Git 仓库核心管理", analysis)
        self.assertIn("不得出现", analysis)


if __name__ == "__main__":
    unittest.main()
