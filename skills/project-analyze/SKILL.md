---
name: project-analyze
description: 将本地项目分析为可复用的 Project Index，包含结构、模块、入口、技术栈事实和分析状态；在功能发现前或项目发生实质变化时使用。
---

# Analyze project

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Read `${CLAUDE_PLUGIN_ROOT}/references/core-cli.md`. Run `project analyze ps_ID` for the rebuildable baseline, then perform semantic cross-checking. If you extend the index, submit the complete index through `project write-index`; its evidence validation is mandatory.

Work local-first. Read project code, README/docs, tests, routes, schemas, configuration, and architecture clues. Build a Project Index, not a user Knowledge Note. In an agent-authored index, write human-facing Feature names, goals, flow summaries, learning-value reasons, and limitations in Chinese while preserving routes, code symbols, paths, and professional terms.

Reuse the previous index when the analyzed commit is still applicable. If commit changed, prefer incremental re-analysis. Record limitations and uncertain dynamic/generated areas.

Do not teach yet and do not create Knowledge Nodes merely because a technology appears in dependencies.

If the Project Index is missing or stale, rebuild it from the current source. Never recover it by copying content into `knowledge/`.
