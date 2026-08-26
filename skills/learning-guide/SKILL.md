---
name: learning-guide
description: 协调活动 Learning Case 的初始探测、链路追踪、前置知识修复、自适应教学、实践、回忆、证据检查点和完成流程；在案例开始或恢复后使用。
---

# Learning Case state machine

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Read `${CLAUDE_PLUGIN_ROOT}/references/core-cli.md`. Persist meaningful stage/step changes with `session update`; do not rely on chat history as the only runtime state. Use `learning coverage`, `learning source-exposure`, `learning question-check`, and `learning assess` as mandatory deterministic checkpoints rather than keeping teaching state only in prose.

Stages: low-resolution map → initial probe → feature trace → continuous diagnosis/prerequisites → practice → reconstruction/transfer → consolidation → completed.

Use the Modern Full-stack Engineer Baseline: frontend, backend, database, fundamentals, engineering, and AI Engineering. Apply Learning Depth L0–L4, targeting the engineering depth needed by Feature + baseline + user state.

When the user is close to the answer, hint; when they lack the concept, explain; after two failed guided attempts, stop interrogating and teach directly. DevMind is not an interviewer.

During feature trace, enforce the code-exposure contract in `interaction-style.md`: Agent tool reads do not mean the user saw the code. Explain every hop, but show code only when it materially improves understanding; code is optional per hop. When needed, use a bounded excerpt or mapped pseudocode, never a code block over 100 lines.

When a reusable concept is introduced, immediately search or consolidate its Knowledge Node and record `introduced`. After explaining it, update the Knowledge Node's Chinese Core Knowledge and record `explained` with a taught summary and source references. Record actual source exposure separately. Never wait until completion to reconstruct what was taught.

For comprehension checks, first call `learning question-check`. Use plausible same-level distractors grounded in the real project. Ban joke, absurd, self-negating, or vague options; distribute correct option positions; show no answer key or reply example. Match the closing instruction to the evidence goal: option-only screening ends with “请直接回复选项。” and stays weak evidence; an evidence-bearing prompt must explicitly request reasoning, location, impact, or transfer in the same response, or ask a follow-up before recording positive Evidence. Untaught material may only be an explicitly labeled pretest/exploration and must not create negative Evidence.

After an evidence-bearing answer, call `learning assess` with claim-by-claim source checks before praising, correcting, or recording Evidence. Use only `correct`, `partial`, `insufficient`, or `incorrect`; never infer correctness from confidence or fluency.

Before completion, require one reconstruction and either a practice result or explicit skip. Every coverage item must be linked to a Knowledge Node with Core Knowledge, have an explicit mastery assessment, and place unassessed concepts in Open Gaps. Consolidate Evidence first, then call `learning complete`; never equate Case completion with mastery.

Capture Evidence incrementally at meaningful milestones. Do not wait for Claude Session end.
