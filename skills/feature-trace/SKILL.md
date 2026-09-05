---
name: feature-trace
description: 沿项目的真实实现路径追踪所选 Learning Case，逐步揭示文件、符号、数据流和工程决策；作为学习主线使用。
---

# Trace the real feature flow

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Start with a low-resolution map such as Frontend → API → Domain → Persistence, not every concrete symbol. This first map is already teaching content: show it to the user and immediately persist it with `learning checkpoint` under a semantic path such as “Git 仓库核心管理 → 核心职责与功能链路” before moving into a deeper implementation detail. Then reveal one verified hop at a time, checkpointing each substantive explanation.

At each hop help the user understand purpose, input, output, why this layer exists, and likely impact of changes. Explain the node's role and implementation logic first, then decide whether code would materially improve understanding. Code display is optional, not a mandatory step for every hop. When it is useful, show the smallest real excerpt or explicitly labeled pseudocode; every code block must stay at or below 100 lines and long implementations must be reduced to accurate pseudocode mapped back to real files and symbols. Preserve opportunities for prediction before revealing details.

Tool reads are Agent-only inspection. Never tell the user “you have seen the code” merely because a Read/Search tool ran. If no excerpt appeared in the response, say only that the Agent inspected it. Include each inspected/explained/shown/navigated source and its exact exposure level in the next `learning checkpoint`; set `teaching_markdown` and `visible_teaching_markdown` to the exact same content that was shown in the response, and use `learning source-exposure` only for a targeted repair. Do not treat passive exposure or Agent inspection as user Evidence.

Do not require the user to leave the learning conversation and find a path merely to answer a normal diagnostic question. When a question depends on control flow or data structure, include the necessary bounded excerpt or mapped pseudocode before the question. Source navigation is a separate application/transfer practice and requires the user's explicit opt-in.

Keep the Feature Flow as the main line. Knowledge concepts are learned because they are required by the flow, not as a detached technology syllabus.
