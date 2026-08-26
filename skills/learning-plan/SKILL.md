---
name: learning-plan
description: 基于有代表性的真实功能构建系统化项目学习计划，以尽量少的重复案例覆盖核心架构、业务领域和工程机制；在用户选择系统学习时使用。
---

# Representative Coverage Learning

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Do not plan to read every file or learn every feature. Build coverage dimensions for domain, architecture layers, data/transaction, async/integration, security/permission, infrastructure, and AI engineering when present.

Choose the smallest practical set of evidence-backed Learning Cases that gives broad representative coverage. Recommend a dependency-aware order, but let the user reorder. Avoid fixed counts; 5–8 is only a common heuristic for medium projects.
