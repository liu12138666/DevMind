from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from devmind_core.analysis import analyze_project
from devmind_core.assets import consolidate_knowledge, create_case, get_case, get_knowledge
from devmind_core.errors import DevMindError
from devmind_core.learning_state import (
    check_question,
    migrate_legacy_session_knowledge,
    record_assessment,
    record_coverage,
    record_learning_checkpoint,
    record_source_exposure,
    resume_context,
)
from devmind_core.markdown import read_markdown, write_markdown
from devmind_core.project import register_project, resolve_project
from devmind_core.session import create_session, get_session, pause_session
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
        self.source_id = source["id"]
        feature = next(
            item
            for item in analyze_project(self.vault, source["id"])["feature_inventory"]
            if item["status"] == "verified"
        )
        started = start_learning_case(self.vault, source["id"], feature["id"])
        self.feature_id = feature["id"]
        self.case_id = started["case"]["id"]
        self.session_id = started["session"]["id"]
        self.knowledge = started["knowledge_document"]

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _checkpoint(self, data: dict) -> dict:
        payload = dict(data)
        payload.setdefault("visible_teaching_markdown", payload["teaching_markdown"])
        return record_learning_checkpoint(self.vault, self.session_id, payload)

    def _coverage(self, stage: str = "explained", assessment: dict | None = None) -> None:
        revision = get_knowledge(self.vault, self.knowledge["id"])["metadata"][
            "content_revision"
        ]
        self._checkpoint(
            {
                "concept": "服务边界",
                "stage": stage,
                "heading_path": ["后端请求处理", "服务边界"],
                "teaching_markdown": (
                    "服务边界把请求接收、业务编排与数据写入职责分离。路由负责接收请求，"
                    "服务层组织业务步骤，最后调用持久化逻辑保存数据。"
                ),
                "preview_summary": "服务边界把请求接收、业务编排与数据写入职责分离。",
                "expected_revision": revision,
                "source_refs": [{"relative_path": "services/item.ts"}],
                **({"assessment": assessment} if assessment is not None else {}),
            },
        )

    def _question_payload(self, kind: str, concept: str) -> dict:
        return {
            "kind": kind,
            "concepts": [concept],
            "question": "如果持久化失败，服务边界应该如何向上游表达结果？",
            "transformation": "condition_change",
            "novel_context": "把正常保存改为持久化失败场景。",
            "expected_reasoning": ["区分服务编排与持久化职责", "判断失败如何传播"],
            "context_mode": "no_code",
            "requires_user_navigation": False,
        }

    def test_question_gate_and_source_backed_assessment(self) -> None:
        record_coverage(
            self.vault,
            self.session_id,
            {
                "concept": "服务边界",
                "stage": "introduced",
            },
        )
        blocked = check_question(
            self.vault,
            self.session_id,
            self._question_payload("comprehension", "服务边界"),
        )
        self.assertFalse(blocked["allowed"])
        record_coverage(
            self.vault,
            self.session_id,
            {
                "concept": "服务边界",
                "stage": "explained",
                "taught_summary": "服务边界已经被标记为讲解完成，但没有可见教学 checkpoint。",
                "block_ids": ["tb_not_created_by_checkpoint"],
                "visible_teaching_verified": True,
            },
        )
        uncheckpointed = check_question(
            self.vault,
            self.session_id,
            self._question_payload("comprehension", "服务边界"),
        )
        self.assertFalse(uncheckpointed["allowed"])
        self.assertTrue(uncheckpointed["missing"][0]["teaching_checkpoint_recorded"])
        self.assertFalse(uncheckpointed["missing"][0]["visible_teaching_verified"])
        self.assertEqual(
            "missing_visible_teaching_checkpoint",
            uncheckpointed["missing"][0]["reason"],
        )
        pretest = check_question(
            self.vault,
            self.session_id,
            {"kind": "pretest", "concepts": ["尚未学习的概念"]},
        )
        self.assertTrue(pretest["allowed"])
        self.assertFalse(pretest["negative_evidence_allowed"])

        self._coverage()
        session_after_checkpoint = get_session(self.vault, self.session_id)
        self.assertTrue(session_after_checkpoint["coverage_ledger"][0]["visible_teaching_verified"])
        self.assertTrue(
            check_question(
                self.vault,
                self.session_id,
                self._question_payload("application", "服务边界"),
            )["allowed"]
        )
        with self.assertRaisesRegex(DevMindError, "expected payload fields"):
            record_assessment(
                self.vault,
                self.session_id,
                {"concept": "服务边界"},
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
        self.assertTrue(assessed["evidence_recorded"])
        knowledge = get_knowledge(self.vault, self.knowledge["id"])
        self.assertEqual("服务边界", knowledge["evidence"][0]["candidate_concept"])
        progress = knowledge["metadata"]["concept_progress"]
        self.assertEqual("correct", progress[0]["assessment"]["result"])
        self.assertEqual("practiced", progress[0]["stage"])
        self.assertTrue(
            check_question(
                self.vault,
                self.session_id,
                self._question_payload("transfer", "服务边界"),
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

    def test_formal_questions_are_self_contained_and_use_visible_code(self) -> None:
        self._coverage()
        with self.assertRaisesRegex(DevMindError, "self-contained"):
            check_question(
                self.vault,
                self.session_id,
                {
                    **self._question_payload("application", "服务边界"),
                    "question": "请打开 services/item.ts 文件并追踪调用流程。",
                },
            )
        excerpt_question = {
            **self._question_payload("application", "服务边界"),
            "context_mode": "inline_excerpt",
            "visible_context": "function createItem(x) { return saveItem(x); }",
            "source_refs": [
                {"relative_path": "services/item.ts", "symbol": "createItem"}
            ],
        }
        with self.assertRaisesRegex(DevMindError, "actually shown"):
            check_question(self.vault, self.session_id, excerpt_question)
        record_source_exposure(
            self.vault,
            self.session_id,
            {
                "relative_path": "services/item.ts",
                "symbol": "createItem",
                "level": "excerpt_shown",
                "line_count": 1,
                "purpose": "为应用题提供会话内代码上下文",
            },
        )
        allowed = check_question(self.vault, self.session_id, excerpt_question)
        self.assertTrue(allowed["allowed"])
        self.assertFalse(allowed["requires_user_navigation"])

    def test_checkpoint_does_not_insert_inside_headings_in_an_existing_block(self) -> None:
        first = self._checkpoint(
            {
                "concept": "仓库实现总览",
                "heading_path": ["Git 仓库核心管理", "仓库实现总览"],
                "teaching_markdown": (
                    "先建立整体边界。\n\n"
                    "## 这是教学内容中的标题\n\n"
                    "这个标题不应被当成 Knowledge 文档的结构。"
                ),
                "visible_teaching_markdown": (
                    "先建立整体边界。\n\n"
                    "## 这是教学内容中的标题\n\n"
                    "这个标题不应被当成 Knowledge 文档的结构。"
                ),
                "preview_summary": "仓库实现先从整体边界开始。",
                "expected_revision": 0,
            },
        )
        second = self._checkpoint(
            {
                "concept": "仓库调用链",
                "heading_path": ["Git 仓库核心管理", "仓库调用链"],
                "teaching_markdown": "模型通过 Repository 抽象进入 Git 操作调用链。",
                "visible_teaching_markdown": "模型通过 Repository 抽象进入 Git 操作调用链。",
                "preview_summary": "Repository 抽象连接模型和 Git 操作调用链。",
                "expected_revision": first["knowledge_section"]["content_revision"],
            },
        )
        document = get_knowledge(self.vault, self.knowledge["id"])
        body = document["body"]
        self.assertEqual(2, body.count("<!-- devmind:block:start"))
        self.assertEqual(2, body.count("<!-- devmind:block:end -->"))
        first_start = body.index(first["knowledge_section"]["block"]["id"])
        second_start = body.index(second["knowledge_section"]["block"]["id"])
        self.assertLess(first_start, second_start)
        outline_titles = [item["title"] for item in second["knowledge_section"]["outline"]]
        self.assertNotIn("这是教学内容中的标题", outline_titles)
        self.assertNotIn(
            "<!-- devmind:block:start id=\"" + second["knowledge_section"]["block"]["id"] + "\" -->",
            body[body.index("<!-- devmind:block:start id=\"" + first["knowledge_section"]["block"]["id"] + "\" -->") : body.index("<!-- devmind:block:end -->", body.index("<!-- devmind:block:start id=\"" + first["knowledge_section"]["block"]["id"] + "\" -->"))],
        )

    def test_checkpoint_requires_visible_teaching_echo(self) -> None:
        with self.assertRaisesRegex(DevMindError, "visible_teaching_markdown"):
            record_learning_checkpoint(
                self.vault,
                self.session_id,
                {
                    "concept": "可见内容契约",
                    "heading_path": ["Git 仓库核心管理", "可见内容契约"],
                    "teaching_markdown": "这段内容没有对应的可见教学回声。",
                    "preview_summary": "教学 checkpoint 必须携带可见内容回声。",
                    "expected_revision": 0,
                },
            )

    def test_checkpoint_rejects_hidden_content_when_visible_echo_differs(self) -> None:
        with self.assertRaisesRegex(DevMindError, "exactly match visible_teaching_markdown"):
            record_learning_checkpoint(
                self.vault,
                self.session_id,
                {
                    "concept": "可见内容契约",
                    "heading_path": ["Git 仓库核心管理", "可见内容契约"],
                    "teaching_markdown": "这是没有展示给用户的扩展详解。",
                    "visible_teaching_markdown": "用户实际看到的简短解释。",
                    "preview_summary": "持久化内容必须与用户看到的内容一致。",
                    "expected_revision": 0,
                },
            )

    def test_block_updates_detect_stale_revision_and_manual_edits(self) -> None:
        first = self._checkpoint(
            {
                "concept": "服务调用",
                "heading_path": ["后端请求处理", "服务调用"],
                "teaching_markdown": (
                    "路由调用服务层后，服务层再调用数据保存逻辑。这个边界让 HTTP 入口"
                    "与业务编排保持分离。"
                ),
                "preview_summary": "服务层位于 HTTP 入口和数据保存逻辑之间。",
                "expected_revision": 0,
            },
        )
        block = first["knowledge_section"]["block"]
        with self.assertRaisesRegex(DevMindError, "stale Knowledge revision"):
            self._checkpoint(
                {
                    "concept": "失败传播",
                    "heading_path": ["后端请求处理", "失败传播"],
                    "teaching_markdown": (
                        "保存失败后，服务层需要把失败结果传递给上游调用者，不能返回成功。"
                        "上游据此形成正确的响应。"
                    ),
                    "preview_summary": "服务层必须把持久化失败传递给上游。",
                    "expected_revision": 0,
                },
            )
        path = self.vault / self.knowledge["path"]
        raw = path.read_text(encoding="utf-8")
        path.write_text(
            raw.replace("这个边界让 HTTP 入口", "用户手工补充：这个边界让 HTTP 入口"),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(DevMindError, "edited outside DevMind"):
            self._checkpoint(
                {
                    "concept": "服务调用",
                    "heading_path": ["后端请求处理", "服务调用"],
                    "teaching_markdown": (
                        "路由调用服务层后，服务层负责业务编排并调用数据保存逻辑。"
                        "这个职责边界降低了入口层的复杂度。"
                    ),
                    "preview_summary": "服务层承担入口之后的业务编排。",
                    "block_id": block["id"],
                    "expected_content_hash": block["content_hash"],
                    "expected_revision": 1,
                },
            )

    def test_managed_preview_edit_is_not_silently_overwritten(self) -> None:
        self._coverage()
        path = self.vault / self.knowledge["path"]
        metadata, body = read_markdown(path)
        body = body.replace(
            "- 服务边界把请求接收、业务编排与数据写入职责分离。",
            "- 用户手工修改了这条快速预览。",
        )
        write_markdown(path, metadata, body)
        with self.assertRaisesRegex(DevMindError, "managed quick preview"):
            self._checkpoint(
                {
                    "concept": "失败传播",
                    "heading_path": ["后端请求处理", "失败传播"],
                    "teaching_markdown": (
                        "持久化失败后，服务层必须向调用者返回失败结果。调用者再决定如何"
                        "形成响应，不能把失败伪装成成功。"
                    ),
                    "preview_summary": "服务层必须向调用者传播持久化失败。",
                    "expected_revision": 1,
                },
            )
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
        self.assertIsNotNone(context["knowledge_document"])

    def test_one_session_uses_one_semantic_chinese_document_and_merges_outline(self) -> None:
        self.assertEqual("engineering/project", self.knowledge["metadata"]["category"])
        self.assertEqual("project", Path(self.knowledge["path"]).parent.name)
        self.assertNotIn(self.knowledge["id"], Path(self.knowledge["path"]).name)
        self.assertIn("学习", Path(self.knowledge["path"]).stem)
        for generic in ("第一次交互", "用户问题", "AI 回答", "知识点 1"):
            with self.subTest(generic=generic), self.assertRaisesRegex(
                DevMindError, "actual learning subject"
            ):
                self._checkpoint(
                    {
                        "heading_path": [generic],
                        "teaching_markdown": "这里包含完整的中文教学内容，但标题没有知识语义。",
                        "preview_summary": "通用标题不能表达真实知识主题。",
                        "expected_revision": get_knowledge(
                            self.vault, self.knowledge["id"]
                        )["metadata"]["content_revision"],
                    },
                )
        worktree = self._checkpoint(
            {
                "heading_path": ["Git 基础概念", "工作区"],
                "teaching_markdown": (
                    "工作区是开发者直接编辑文件的目录。文件发生修改后，变化首先存在于"
                    "工作区，还没有进入下一次提交。"
                ),
                "preview_summary": "工作区保存开发者尚未加入下一次提交的文件修改。",
                "expected_revision": 0,
            },
        )
        self._checkpoint(
            {
                "heading_path": ["Git 基础概念", "暂存区"],
                "teaching_markdown": (
                    "暂存区保存下一次准备提交的文件状态。只有显式加入暂存区的修改，"
                    "才会成为后续提交的候选内容。"
                ),
                "preview_summary": "暂存区保存下一次提交所选择的文件状态。",
                "expected_revision": 1,
            },
        )
        self._checkpoint(
            {
                "heading_path": ["Git 基础概念", "工作区"],
                "teaching_markdown": (
                    "工作区是开发者直接编辑文件的目录。修改完成后，可以选择把其中一部分"
                    "加入暂存区，因此工作区内容不一定与下一次提交完全一致。"
                ),
                "preview_summary": "工作区修改可以按需加入暂存区，不必全部进入下一次提交。",
                "block_id": worktree["knowledge_section"]["block"]["id"],
                "expected_content_hash": worktree["knowledge_section"]["block"][
                    "content_hash"
                ],
                "expected_revision": 2,
            },
        )
        knowledge = get_knowledge(self.vault, self.knowledge["id"])
        self.assertEqual(1, knowledge["body"].count("## Git 基础概念"))
        self.assertEqual(1, knowledge["body"].count("### 工作区"))
        self.assertEqual(1, knowledge["body"].count("### 暂存区"))
        self.assertNotIn("## 核心知识", knowledge["body"])
        self.assertIn("## 快速预览", knowledge["body"])
        self.assertIn("工作区修改可以按需加入暂存区", knowledge["body"])
        self.assertNotIn("尚未加入下一次提交的文件修改", knowledge["body"])
        self.assertEqual(2, len(knowledge["metadata"]["learning_blocks"]))
        self.assertEqual(3, knowledge["metadata"]["content_revision"])
        self.assertEqual(2, len(knowledge["metadata"]["concept_progress"]))
        self.assertEqual(
            ["Git 基础概念", "工作区"],
            knowledge["metadata"]["concept_progress"][0]["heading_path"],
        )
        session = get_session(self.vault, self.session_id)
        self.assertEqual(2, len(session["coverage_ledger"]))
        self.assertEqual(
            {self.knowledge["id"]},
            {item["knowledge_id"] for item in session["coverage_ledger"]},
        )

        pause_session(self.vault, self.session_id)
        continued = start_learning_case(
            self.vault,
            self.source_id,
            self.feature_id,
            knowledge_title=self.knowledge["metadata"]["name"],
        )
        self.assertEqual(self.knowledge["id"], continued["knowledge_document"]["id"])
        document = get_knowledge(self.vault, self.knowledge["id"])
        self.assertEqual(2, len(document["metadata"]["learning_session_ids"]))

    def test_related_learning_gap_is_nested_under_dedicated_section(self) -> None:
        revision = get_knowledge(self.vault, self.knowledge["id"])["metadata"]["content_revision"]
        result = self._checkpoint(
            {
                "concept": "Runner 心跳",
                "knowledge_target": {"kind": "related_gap"},
                "heading_path": ["Runner 心跳"],
                "teaching_markdown": "Runner 每 3 秒发起一次请求；该请求既刷新 Runner 状态，也负责拉取可执行 Job。",
                "preview_summary": "Runner 心跳同时承担状态更新和 Job 请求触发。",
                "expected_revision": revision,
            }
        )
        self.assertEqual("related_gap", result["coverage"]["knowledge_target_kind"])
        self.assertEqual(["相关知识补充", "Runner 心跳"], result["coverage"]["heading_path"])
        document = get_knowledge(self.vault, self.knowledge["id"])
        self.assertIn("## 相关知识补充", document["body"])
        self.assertIn("### Runner 心跳", document["body"])
        self.assertIn("Runner 心跳同时承担状态更新", document["body"])

    def test_independent_topic_is_peer_document_and_reused_by_name(self) -> None:
        target = {
            "kind": "independent_topic",
            "name": "虚拟机与裸金属",
            "category": "engineering",
            "aliases": ["虚拟化与裸金属"],
        }
        first = self._checkpoint(
            {
                "concept": "虚拟机与裸金属",
                "knowledge_target": target,
                "heading_path": ["虚拟机与裸金属", "运行形态"],
                "teaching_markdown": "虚拟机通过虚拟化层共享物理资源，裸金属直接运行在物理主机上。",
                "preview_summary": "虚拟机经过虚拟化层，裸金属直接使用物理主机。",
                "expected_revision": 0,
            }
        )
        independent_id = first["coverage"]["knowledge_id"]
        self.assertNotEqual(self.knowledge["id"], independent_id)
        self.assertEqual("independent_topic", first["coverage"]["knowledge_target_kind"])
        session = get_session(self.vault, self.session_id)
        self.assertEqual(
            {self.knowledge["id"], independent_id}, set(session["knowledge_document_ids"])
        )
        primary = get_knowledge(self.vault, self.knowledge["id"])
        independent = get_knowledge(self.vault, independent_id)
        self.assertNotIn("虚拟机通过虚拟化层", primary["body"])
        self.assertIn("虚拟机通过虚拟化层", independent["body"])

        second = self._checkpoint(
            {
                "concept": "虚拟机隔离",
                "knowledge_target": {
                    "kind": "independent_topic",
                    "name": "虚拟机与裸金属",
                    "aliases": ["虚拟化与裸金属"],
                },
                "heading_path": ["隔离边界", "虚拟机隔离"],
                "teaching_markdown": "虚拟机隔离依赖虚拟化层对计算、内存和设备访问的边界控制；裸金属则不经过这层隔离。",
                "preview_summary": "虚拟机隔离依赖虚拟化层控制资源访问边界。",
                "expected_revision": 1,
            }
        )
        self.assertEqual(independent_id, second["coverage"]["knowledge_id"])
        self.assertEqual(2, len(get_session(self.vault, self.session_id)["knowledge_document_ids"]))
        independent = get_knowledge(self.vault, independent_id)
        self.assertTrue(independent["body"].startswith("# 虚拟机与裸金属\n"))
        self.assertIn("### 虚拟机隔离", independent["body"])

    def test_explicit_project_subject_routes_new_topic_to_human_readable_directory(self) -> None:
        pause_session(self.vault, self.session_id)
        started = start_learning_case(
            self.vault,
            self.source_id,
            self.feature_id,
            knowledge_title="GitLab Pipeline 创建流程学习",
            knowledge_subject="GitLab",
        )
        self.assertEqual(
            "engineering/GitLab", started["knowledge_document"]["metadata"]["category"]
        )
        self.assertEqual("GitLab", Path(started["knowledge_document"]["path"]).parent.name)

    def test_legacy_multi_node_session_can_be_merged_without_deleting_old_files(self) -> None:
        pause_session(self.vault, self.session_id)
        case = create_case(
            self.vault,
            {
                "name": "遗留知识迁移",
                "project_source_id": self.source_id,
                "feature_evidence": ["routes/items.ts", "services/item.ts"],
            },
        )
        first = consolidate_knowledge(
            self.vault,
            {
                "name": "工作区",
                "category": "engineering",
                "state": "unknown",
                "learning_case_ids": [case["id"]],
                "core_knowledge": "工作区用于直接修改文件。",
            },
        )
        second = consolidate_knowledge(
            self.vault,
            {
                "name": "暂存区",
                "category": "engineering",
                "state": "unknown",
                "source_cases": [case["id"]],
                "core_knowledge": "暂存区保存准备提交的状态。",
            },
        )
        legacy = create_session(
            self.vault,
            {
                "learning_case_id": case["id"],
                "project_source_id": self.source_id,
            },
        )
        for concept, knowledge_id in (("工作区", first["id"]), ("暂存区", second["id"])):
            record_coverage(
                self.vault,
                legacy["id"],
                {
                    "concept": concept,
                    "knowledge_id": knowledge_id,
                    "stage": "explained",
                    "taught_summary": f"讲解了{concept}。",
                },
            )
        migrated = migrate_legacy_session_knowledge(
            self.vault,
            legacy["id"],
            {
                "name": "Git版本控制学习",
                "category": "engineering",
                "sections": [
                    {
                        "concept": "工作区",
                        "heading_path": ["Git 基础概念", "工作区"],
                        "content": "工作区用于直接修改文件。",
                    },
                    {
                        "concept": "暂存区",
                        "heading_path": ["Git 基础概念", "暂存区"],
                        "content": "暂存区保存准备提交的文件状态。",
                    },
                ],
            },
        )
        document_id = migrated["knowledge_document"]["id"]
        self.assertEqual(document_id, get_session(self.vault, legacy["id"])["knowledge_document_id"])
        self.assertEqual([document_id], get_case(self.vault, case["id"])["metadata"]["knowledge_ids"])
        self.assertTrue((self.vault / first["path"]).is_file())
        self.assertTrue((self.vault / second["path"]).is_file())
        self.assertEqual({first["id"], second["id"]}, set(migrated["legacy_knowledge_ids_preserved"]))


if __name__ == "__main__":
    unittest.main()
