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
        self.assertIn("knowledge consolidate", self.skill("consolidate"))
        self.assertIn("mental_model_verified", self.skill("consolidate"))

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
        for command in (
            "learning coverage",
            "learning source-exposure",
            "learning question-check",
            "learning assess",
        ):
            self.assertIn(command, policy)
        self.assertIn("introduced → explained → practiced → verified", policy)
        self.assertIn("答错不得形成负向 Evidence", policy)
        self.assertIn("correct`（正确）", policy)
        self.assertIn("不能只凭措辞流畅或迎合用户意图判定", policy)
        self.assertIn("learning question-check", guide)
        self.assertIn("claim-by-claim source checks", guide)
        self.assertIn("learning resume-context", resume)
        self.assertIn("raw transcript is provenance, not canonical state", resume)


if __name__ == "__main__":
    unittest.main()
