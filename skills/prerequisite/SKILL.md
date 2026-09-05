---
name: prerequisite
description: 利用用户现有知识图谱检查、诊断并最小化补齐当前 Learning Case 所需的前置知识；当功能概念依赖尚未确认的知识时使用。
---

# Minimum Viable Prerequisite Knowledge (MVPK)

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

1. Read the current Session Knowledge outline and query existing topic documents before teaching anything new. During an active Session, prerequisites are added under the same assigned Knowledge document rather than creating a per-concept file.
2. Judge whether current state/confidence/evidence supports the target depth of the current Feature.
3. If uncertain, ask at most the smallest high-information check needed.
4. If insufficient, ask whether the user wants to learn the prerequisite now.
5. Teach only the minimum depth needed to unblock the Feature; do not recursively expand into unrelated internals.
6. Persist the prerequisite explanation through `learning checkpoint` under a meaningful Chinese heading path. During later learning, any new misconception about the prerequisite creates new Evidence and may require re-evaluation/repair.
