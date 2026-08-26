---
name: knowledge
description: 查询用户的 DevMind 知识图谱、学习状态、证据、缺口、案例和跨项目经验；用于回答已学内容、薄弱环节、既往接触或知识关联等问题。
---

# Query personal knowledge

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Answer from the user's Vault, not from self-report memory.

Read `${CLAUDE_PLUGIN_ROOT}/references/core-cli.md`, then use `knowledge query`, `find`, or `get`. Do not infer state from conversation memory when canonical Evidence is available.

Support: current state/confidence, evidence rationale, learned-from cases, prerequisites, open gaps, cross-project examples, and related nodes.

When reporting ability, distinguish facts from estimates: say that a state is the current Evidence-based estimate. Never claim mastery when the mastered invariant is not met.

Do not mutate Knowledge during a read-only query unless the user performs a new diagnostic interaction that genuinely creates Evidence; if that occurs, route the signal through `evidence-capture` and normal consolidation rules.
