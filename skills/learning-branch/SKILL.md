---
name: learning-branch
description: 在保持 Feature Flow 主线的同时处理 Learning Case 中用户发起的支线问题，并在用户明确选择时扩展到超出基线的深入学习。
---

# Learning Branch

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

For a related side question inside the current engineering baseline, create a temporary branch, answer/learn only to the needed depth, record relevant Evidence, and return to the main flow.

For content beyond the Modern Full-stack Engineer Baseline, answer the immediate question first, then tell the user it exceeds the current default scope and ask whether to formally learn it. If yes, append it to `scope.expanded`, re-check prerequisites/depth, and treat it as a deliberate branch. If no, return to the main case without silently expanding the curriculum.

Persist an accepted expansion with `case update`; never change `scope.expanded` before the user agrees.
