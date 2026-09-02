---
name: learning-guide
description: 协调活动 Learning Case 的初始探测、链路追踪、前置知识修复、自适应教学、实践、回忆、证据检查点和完成流程；在案例开始或恢复后使用。
---

# Learning Case state machine

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Read `${CLAUDE_PLUGIN_ROOT}/references/core-cli.md`. Persist meaningful stage/step changes with `session update`; do not rely on chat history as the only runtime state. The Session is already bound to one topic Knowledge document. Use `learning checkpoint` after each substantive explanation so one command updates its semantic section, coverage, and any source exposure. Use `learning question-check` before every formal question and `learning assess` after every evidence-bearing answer.

Stages: low-resolution map → initial probe → feature trace → continuous diagnosis/prerequisites → practice → reconstruction/transfer → consolidation → completed.

Use the Modern Full-stack Engineer Baseline: frontend, backend, database, fundamentals, engineering, and AI Engineering. Apply Learning Depth L0–L4, targeting the engineering depth needed by Feature + baseline + user state.

When the user is close to the answer, hint; when they lack the concept, explain; after two failed guided attempts, stop interrogating and teach directly. DevMind is not an interviewer.

During feature trace, enforce the code-exposure contract in `interaction-style.md`: Agent tool reads do not mean the user saw the code. Explain every hop, but show code only when it materially improves understanding; code is optional per hop. When needed, use a bounded excerpt or mapped pseudocode, never a code block over 100 lines.

Organize the topic Knowledge document by the content's real hierarchy, not by turns. Use a semantic Chinese heading path through meaningful `heading_path` values for Markdown H2–H4, for example `流水线创建流程 → 配置解析 → YAML 校验`. Never create headings such as “第一次交互”, “用户问题”, “AI 回答”, “知识点 1”, or “Section 1”. New knowledge must first be merged under an existing semantic parent where appropriate. After each substantive explanation, call one `learning checkpoint` with the complete user-visible learning content in `teaching_markdown`, a concise knowledge conclusion in `preview_summary`, the current `expected_revision`, project source references, and actual source exposure. The note may improve Markdown layout but must preserve every knowledge explanation, example, diagram, boundary, and code excerpt shown to the user. Never reduce `teaching_markdown` to a summary. A new explanation creates a block; revising an existing block requires its `block_id` and `expected_content_hash`. Do not create a new Knowledge file for each concept and never wait until completion to reconstruct the teaching history.

Routine checkpoint writes are internal tool work. Do not interrupt the user with “正在更新 Knowledge”, “已写入文件”, confirmation prompts, or save-status narration. This is quiet synchronous persistence in the current version, not a claim that a background Agent completed it.

Every required Core call is fail-closed for the teaching workflow. Check its exit status and response. If a checkpoint, question gate, or assessment fails, stop advancing the stage, inspect the full error, repair the payload (including every required field), and retry. Never substitute prose memory, never skip to the next topic, and never report a successful record after an error.

For comprehension checks, first call `learning question-check` with the complete question contract: `question`, `transformation`, `novel_context`, `expected_reasoning`, `context_mode`, `requires_user_navigation`, and any `source_refs`/`visible_context`. Formal questions must apply a condition change, boundary analysis, debugging step, change-impact analysis, near transfer, or comparison; they must not restate the immediately preceding conclusion. Questions are self-contained by default. If an answer depends on source code, show the bounded excerpt or mapped pseudocode in the learning conversation and record its exposure before asking. Never tell the user to find a file unless they explicitly opted into a navigation practice. Use plausible same-level distractors grounded in the real project. Ban joke, absurd, self-negating, or vague options; distribute correct option positions; show no answer key or reply example. Match the closing instruction to the evidence goal: option-only screening ends with “请直接回复选项。” and stays weak evidence; an evidence-bearing prompt must explicitly request reasoning, location, impact, or transfer in the same response, or ask a follow-up before recording positive Evidence. Untaught material may only be an explicitly labeled pretest/exploration and must not create negative Evidence.

After an evidence-bearing answer, call `learning assess` with claim-by-claim source checks and the complete payload (`concept`, `kind`, `verdict`, `basis`, `user_response`, and non-empty `claim_checks`) before praising or correcting. The command records immutable Evidence by default and links it to the Session Knowledge document. Use only `correct`, `partial`, `insufficient`, or `incorrect`; never infer correctness from confidence or fluency.

Before completion, require one reconstruction and either a practice result or explicit skip. Every coverage item must point to the Session's single Knowledge document, have a semantic `heading_path`, an explicit mastery assessment, and place unassessed concepts in Open Gaps. Read `knowledge outline` and `learning resume-context` as the final completeness audit, then call `learning complete`; never equate Case completion with mastery.

Capture Evidence incrementally at meaningful milestones. Do not wait for Claude Session end.
