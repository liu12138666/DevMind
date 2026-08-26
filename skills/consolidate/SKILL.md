---
name: consolidate
description: 在学习里程碑或 Learning Case 完成时，将累积证据整合为规范的知识节点、定性状态与置信度、关系、案例和待补缺口。
---

# Knowledge Consolidation

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Read `${CLAUDE_PLUGIN_ROOT}/references/core-cli.md`. Gather immutable Evidence IDs and submit the estimate through `knowledge consolidate`; never directly write a Knowledge file or registry.

Create or update a Knowledge Node as soon as a reusable concept has been substantively explained, so the Agent-authored Core Knowledge is not lost. Re-estimate user state at meaningful Evidence milestones and case completion, not on every sentence and not at Claude SessionEnd. Pair the Knowledge update with `learning coverage`; the coverage ledger records what was taught while Evidence records what the user demonstrated.

For each concept: search/reuse existing Knowledge Node before creating a new one. Use a Chinese canonical name and keep common English professional names in `aliases`; write every human-readable section in Chinese. Re-estimate `unknown → exposed → understanding → applying → mastered` with `low|medium|high` confidence from supporting and contradictory Evidence. Weak contradiction lowers confidence first; verified/repeated contradiction may lower state.

Never grant mastered from one project. Require cross-context transfer and high confidence.

Only submit `mental_model` when it is derived from a verified user reconstruction, with `mental_model_verified: true`. Search/reuse is enforced by exact names and aliases; inspect semantically similar results before choosing a new name.

`My Mental Model` must be user-derived and validated; do not replace it with generic AI prose. `Core Knowledge` may be maintained by the Agent. Incorrect raw user beliefs remain in Evidence, not canonical mental model.
