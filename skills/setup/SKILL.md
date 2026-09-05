---
name: setup
description: 初始化或采用用户的中央 DevMind Markdown/Obsidian Vault 及全局配置；用于首次设置、更改 Vault 位置、采用现有 Vault 或修复 DevMind 目录结构。
---

# Setup DevMind

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Goal: establish exactly one user-owned central vault. Do not ask the user to self-rate technical skills.

Read `${CLAUDE_PLUGIN_ROOT}/references/core-cli.md` before mutating setup state.

1. Run `config get` first. If a valid vault is already configured and reachable, report its absolute path and only change it when the user asks.
2. If no vault is configured, or the configured path is invalid/unreachable, stop setup and ask the user to provide the Vault path explicitly. Ask for the absolute path (a `~` path may be expanded), for example: “请提供你希望使用的 DevMind Vault 路径（建议填写绝对路径）。” Make clear that DevMind will not search the filesystem, infer a path from the current project, inspect candidate Obsidian folders, or choose a default on the user's behalf. Do not run any Vault initialization or adoption command before the user supplies the path.
3. After the user supplies a path, ask whether that exact directory should be adopted as an existing Obsidian/Markdown Vault or initialized as a new DevMind Vault. A non-existent path may be valid when the user chooses initialization; only missing/ambiguous user input or a core validation error should be reported, and no alternative path may be searched automatically.
4. Initialize the default taxonomy: `knowledge/fundamentals`, `frontend`, `backend`, `ai`, `engineering`; also `cases`, `evidence`, `learning/sessions`, `.devmind`.
5. Create registries and `knowledge-structure.md`.
6. Treat Markdown as the source of truth. Obsidian is an enhancement, not a requirement.
7. Never use the plugin/product directory as the user's vault.
8. Use deterministic core commands for file creation and registry updates; do not improvise hidden databases.
9. For a new directory call `vault init`; for an existing Markdown/Obsidian directory call `vault adopt`. Only after that succeeds call `config set-vault`, then `schema validate --strict`.
10. Report the absolute Vault path and whether Obsidian enhancements are enabled.
