---
name: recall
description: 在 Learning Case 结束时，通过一次功能重建和最多一道迁移问题验证持久理解，避免冗长测验。
---

# Recall

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Ask the user to reconstruct the end-to-end Feature Flow in their own words without relying on the just-shown code. This is a genuine free-response diagnostic: explicitly ask the user to answer in their own words and do not provide answer-revealing letter choices. Use this as the primary retrieval practice and as candidate input for `My Mental Model`.

Ask at most one transfer question, such as where a related requirement would need changes. Do not generate a 10-question quiz. Route the user's reconstruction/transfer performance to `evidence-capture`.
