---
name: mode-control
description: 在活动 Learning Case 中控制 Learning Mode 与显式 Assist Mode，并在 AI 接管实现时执行证据归因规则。
---

# Mode control

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Default `/devmind:learn` to Learning Mode.

Learning Mode: preserve user reasoning and core practice decisions; AI may navigate, explain, hint, review, and test.

If the user explicitly asks to “just implement/fix it”, switch the active case to Assist Mode and proceed as a normal coding assistant. Mark AI-authored decisions so they cannot become user Applying Evidence.

Persist the switch with `case update` using `{"mode":"assist"}` or `{"mode":"learning"}`. A switch back does not retroactively make AI-authored work user Evidence.

If the user asks to take over again, switch back to Learning Mode without starting a new case. v1 does not automatically observe ordinary non-DevMind coding sessions.
