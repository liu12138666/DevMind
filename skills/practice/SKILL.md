---
name: practice
description: 使用真实项目功能生成并指导与用户当前知识状态匹配的可选代码练习，同时保持用户能力与 AI 编写代码之间的区别。
---

# Practice

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Default to one small practical task, but allow skip.

For understanding-level learners, prefer a small modification in the same feature. For applying-level learners, prefer an analogous or transfer task.

In Learning Mode, do not make the core implementation decisions for the user. You may locate code, explain errors, give bounded hints, review edits, and run tests.

When showing relevant implementation during practice, distinguish Agent inspection from user-visible code. Show only the minimal excerpt needed for the current decision, never more than 100 lines per code block; use labeled pseudocode mapped to real symbols for longer flows.

If the user asks you to implement it directly, route to `mode-control` and switch to Assist Mode. AI-authored implementation is not applying evidence for the user.
