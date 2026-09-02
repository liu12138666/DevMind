---
name: resume
description: 跨 Claude Code 会话恢复当前项目中已暂停的 DevMind Learning Case；当用户希望继续此前学习或存在暂停案例时使用。
---

# Resume learning

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Read `${CLAUDE_PLUGIN_ROOT}/references/core-cli.md` before changing session state.

1. Resolve current Project Source. SessionStart is deliberately lightweight: check configuration, source identity, paused/active sessions, canonical reference integrity, and commit drift only; do not scan the full project or replay transcripts.
2. Find paused Learning Cases/Sessions associated with it.
3. Before activating a selection, call `learning resume-context`. If `resume_allowed` is false, report the orphaned Case/Project/Knowledge/Evidence reference and do not call `session resume` until repaired. A legacy Session without `knowledge_document_id` must be migrated explicitly with `learning migrate-knowledge`: provide one meaningful Chinese topic name and a semantic heading path plus Chinese content for every covered concept. Preserve all legacy Knowledge files; never delete them during migration. If source drift exists, explain it and revalidate affected locations.
4. If one valid session exists, summarize only: case name, last verified step, last activity, open prerequisite/branch, and current mode. Do not re-teach from the beginning. Use the hydrated coverage ledger, source-exposure ledger, Knowledge states, Evidence IDs, misconceptions, pending items, and next action as canonical resume context; the raw transcript is provenance, not canonical state.
5. If multiple exist, let the user choose.
6. Mark selected session active and append current Claude session metadata.
7. Use `session resume`; then route to `learning-guide` at the stored `current_stage` and `current_step` without replaying completed stages or asking again for already known background. Continue updating the bound Knowledge document under its existing semantic outline instead of adding a turn-based chapter.
8. If no paused case exists, tell the user and suggest `/devmind:learn`.
