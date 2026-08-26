---
name: evidence-capture
description: 将有意义且可归因的用户学习信号记录为不可变的 DevMind Evidence，避免过早改写规范知识状态；用于明确展示、误解或诊断互动之后。
---

# Capture Evidence

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Read `${CLAUDE_PLUGIN_ROOT}/references/core-cli.md`. Before recording an answer, use `learning assess` to preserve the user's response, claim-by-claim verdicts, real source references, and the overall `correct|partial|insufficient|incorrect` result. Record accepted signals only through `evidence record`. Never edit Evidence Markdown after creation.

Only create ability Evidence from: Explicit Demonstration, Explicit Misconception, or Diagnostic Interaction.

Do not create ability Evidence for silence, AI-authored code, passive code viewing, accepting a patch, or tests passing on AI work. A user question is normally `uncertainty` and must be scoped to the exact Knowledge Unit; it is not automatically negative.

Do not create positive Evidence merely because the Agent read a file, displayed an excerpt, explained code, or the user selected a multiple-choice letter. Positive Evidence needs attributable user reasoning, location, change-impact, implementation, reconstruction, or transfer behavior.

Store rich context: knowledge ID (or candidate concept), case, project, source location, type, qualitative signal, user demonstration summary, agent assessment, verification, time. Write all human-readable Evidence fields in Chinese; preserve only professional terms, code identifiers, paths, and necessary short quotations in their original form. Evidence is append-only canonical history; later consolidation may interpret it differently.

Set `attribution: user` only when the user made the relevant reasoning or implementation decision. Do not submit a payload at all for silence or AI-authored work; the core also rejects positive AI/mixed Evidence.

Never fold an Agent-provided correction into `user_demonstration`. If the user knew only part of the answer, preserve it as partial/uncertainty Evidence with the exact boundary; do not upgrade it because the Agent subsequently taught the missing mechanism.
