---
name: consolidate
description: 在学习里程碑或 Learning Case 完成时，将累积证据整合为规范的知识节点、定性状态与置信度、关系、案例和待补缺口。
---

# Knowledge Consolidation

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Read `${CLAUDE_PLUGIN_ROOT}/references/core-cli.md`. During an active Learning Session, write teaching content only through `learning checkpoint`; never directly write a Knowledge file or registry. `knowledge consolidate` remains the compatibility path for legacy standalone concept nodes and for changing evidence-based state estimates.

Each new Learning Session has one primary assigned `learning_topic` Knowledge document. Small clarification gaps use `knowledge_target.kind=related_gap` and go under the primary document’s `相关知识补充` H2. A systematic independent knowledge class uses `independent_topic`: search/reuse an existing peer `learning_topic`, or create one, then upsert the complete visible teaching block there with `learning checkpoint`. Do not create a file per concept. Re-estimate user state at meaningful Evidence milestones and case completion, not on every sentence and not at Claude SessionEnd. Coverage records what was taught while Evidence records what the user demonstrated.

The canonical body uses stable teaching blocks. `teaching_markdown` preserves the complete learning content shown to the user, while `preview_summary` contributes one concise conclusion to the managed `快速预览` section. Never replace a whole semantic section with a short recap. Append a new block for a new teaching unit; update an existing block only with its current `block_id`, `expected_content_hash`, and document `expected_revision`.

Use a Chinese canonical topic filename and title, keep common English professional names in `aliases`, and write every human-readable heading and explanation in Chinese. Do not create one file per concept. Re-estimate `unknown → exposed → understanding → applying → mastered` with `low|medium|high` confidence only from supporting and contradictory Evidence. Teaching alone leaves the ability estimate at `unknown`; it does not require fabricated Evidence. Weak contradiction lowers confidence first; verified/repeated contradiction may lower state.

Never grant mastered from one project. Require cross-context transfer and high confidence.

Only submit `mental_model` when it is derived from a verified user reconstruction, with `mental_model_verified: true`. Search/reuse is enforced by exact names and aliases; inspect semantically similar results before choosing a new name.

`My Mental Model` must be user-derived and validated; do not replace it with generic AI prose. `Core Knowledge` may be maintained by the Agent. Incorrect raw user beliefs remain in Evidence, not canonical mental model.
