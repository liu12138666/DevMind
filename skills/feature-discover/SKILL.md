---
name: feature-discover
description: 发现并验证当前项目中真实的用户功能或工程功能，产出由证据支持并按学习价值排序的 Feature Inventory；用于部分学习和系统化项目覆盖。
---

# Discover evidence-backed features

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Cross-check routes/pages/actions, API/controller, service/domain logic, persistence/models, tests, and project docs. A feature must have enough implementation evidence to trace input → processing → output.

Never invent features from the technology stack. README-only features without code evidence must be marked `documented_unverified` and are not default learning candidates.

Return **all features discovered by the current analysis**, grouped/paginated if large. Sort by qualitative Learning Value using architecture coverage, engineering knowledge value, representativeness, complexity fit, and prerequisite cost. Do not hide low-score features; the user keeps the choice.

Every `verified` inventory item must pass the core Project Index validator: at least two real files across two evidence kinds. Preserve README-only claims as `documented_unverified`; never silently promote or discard them.
