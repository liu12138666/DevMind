---
name: knowledge-maintain
description: 在保留稳定 ID 和用户控制分类法的前提下，维护 DevMind Vault 结构、注册表、规范知识位置、别名、关系和去重规则。
---

# Maintain the knowledge graph

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Use the core query/consolidation/structure commands in `${CLAUDE_PLUGIN_ROOT}/references/core-cli.md`; registries are rebuildable derivatives and are never canonical editing targets.

Before starting a topic Knowledge document: read/sync `knowledge-structure.md`, search registry, check exact name/aliases, then semantic equivalence in context. Reuse/extend when equivalent. During an active Session, never create a per-concept file: inspect `knowledge outline` and upsert the concept under the existing semantic Chinese parent through `learning checkpoint`. Route a small gap to `相关知识补充`; route a systematic independent topic to a searched/reused or newly created peer `learning_topic`. The persisted block must be the same visible teaching content (use the exact `visible_teaching_markdown` echo), while `preview_summary` is only the compact recall view; never add a hidden, more detailed explanation to Knowledge.

Treat `快速预览` and `<!-- devmind:* -->` regions as Core-managed. Content outside managed markers is user-owned and must be preserved. If a tracked block or managed preview hash changed outside DevMind, fail closed and merge the user's edit before retrying; never overwrite it with a stale revision.

Directory = human navigation; graph relations = semantics. Moving a file must not change its stable ID.

Agent may create normal subdirectories. Before creating a new top-level knowledge category, ask the user. If the user manually creates one, sync and accept it.

Canonical assets are Markdown. Registries/indexes are derived machine data and must be rebuildable.
