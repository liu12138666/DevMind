---
name: project-resolve
description: 将当前工作区解析为稳定的 DevMind Project Source，而不把项目本身当作学习目标；在项目分析、学习或恢复之前由内部使用。
---

# Resolve Project Source

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Use `project resolve --cwd "$PWD" --register` from `${CLAUDE_PLUGIN_ROOT}/references/core-cli.md`; never manufacture `ps_*` IDs or edit the project registry directly.

For Git repositories, identify Git root, canonical remote, current commit, and current path. Reuse an existing stable Project Source when the remote/fingerprint matches even if the local path moved. For non-Git projects, use the workspace root/path fingerprint.

Register unknown sources automatically on first learning use. `project_source_id` is source context only; never infer the user's learning objective from it. Use the core for deterministic registry work.
