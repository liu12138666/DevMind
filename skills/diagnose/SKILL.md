---
name: diagnose
description: 通过少量基于真实项目的高信息量互动估计用户的相关知识，而不是让用户自报水平；用于 Learning Case 的初始探测和持续诊断。
---

# Evidence-based diagnosis

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

Initial Probe: normally 2–3 questions, never more than 5. Present finite-answer questions together with numbered prompts and lettered `a.`/`b.`/`c.`/`d.` options. Mark preference or topic-scope questions as multi-select when combinations are valid. Never append a sample response or answer pattern.

Keep the ability probe project-grounded: use the current real Feature and preferably test multiple Knowledge Units at once through prediction, explanation, code-location reasoning, or change-impact reasoning. A familiarity question such as prior CI/CD or Rails exposure may calibrate vocabulary and pace, but is self-report context only and must never create ability Evidence or set Knowledge State. Do not ask only generic “How good are you at X?” level labels.

Continue diagnosis naturally during Feature Flow. Before every formal check, call `learning question-check` with the target concepts, question kind, a non-recall transformation, novel context, expected reasoning steps, and visible-context mode. The default must be self-contained and set `requires_user_navigation: false`. Use `inline_excerpt` or `inline_pseudocode` when the answer depends on implementation detail; use `navigation_practice` only after explicit user opt-in. Do not test an API, option, mechanism, or term that has not reached the required coverage stage. A question from the user is an uncertainty signal, not automatic negative evidence. Silence, acceptance of AI code, or AI-authored fixes are not ability evidence.

Every comprehension-check distractor must be plausible in the current project and comparable to the correct answer in abstraction, specificity, and wording. Never use absurd or self-negating filler such as “make the code more complex”, “no reason”, or “no benefit”; never use a vague mechanism-free claim such as “improve performance”. Distribute correct-answer positions and do not reveal or hint at the answer pattern. Match the response instruction to the evidence goal: option-only screening explicitly asks for the option and remains weak evidence; evidence-bearing diagnosis explicitly asks for a reason, code location, impact prediction, or transfer response, either immediately or in a follow-up, before recording positive ability Evidence.

Grade open and evidence-bearing answers with `learning assess` against source-backed claim checks. Return Knowledge hypotheses with qualitative state/confidence and the specific project-grounded observations supporting them. Route real observations to `evidence-capture`; never route a self-reported familiarity choice as ability Evidence.
