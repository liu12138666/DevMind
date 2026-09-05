---
name: learn
description: 从当前本地项目启动 DevMind 学习流程；当用户希望通过真实功能实现链路系统学习整个项目或学习其中一部分时使用。
---

# Learn from the current project

所有面向用户的自然语言回复必须使用简体中文，包括提问、解释、总结、计划、建议、状态、警告及转述的错误。代码、命令、路径、标识符、数据字段、引用和用户提供的原文保持原样；必要的英文术语须置于中文说明中。即使用户使用其他语言，也不得输出整段英文回复。

凡是向用户提问或向 Vault 写入人类可读内容，必须先读取并严格遵循 `${CLAUDE_PLUGIN_ROOT}/references/interaction-style.md`。

This is the primary orchestrator.

Read `${CLAUDE_PLUGIN_ROOT}/references/core-cli.md` before running the workflow.

1. Ensure a configured vault exists and is reachable; otherwise route to `setup`. When setup is required, do not search the filesystem or infer a Vault path: wait for the user to provide the Vault path explicitly, then resume only after setup succeeds.
2. Route to `project-resolve` to identify the current source. First use automatically registers the source; never require an attach step. At new Claude Session initialization, keep this check lightweight: determine only Vault availability, Project Source identity, paused/active Case references, referential integrity, and commit drift. Do not perform a full project scan, replay a transcript, or ask background questions already stored in a Session.
3. If a paused or active Session exists, offer `/devmind:resume` and let that flow call `learning resume-context`; do not silently start a duplicate Case.
4. Ask one single-choice question using lettered options: `a. 系统学习整个项目` and `b. 学习项目的一部分`; end with “请直接回复选项。” and provide no sample answer. This preference choice is not ability Evidence.
5. Route to `project-analyze` and `feature-discover`, then read the Project Index. For partial learning, show every currently discovered Feature, including low-value and `documented_unverified` entries, with status and evidence summary. Do not offer unverified entries as ready learning cases. Let the user choose a concrete feature/requirement, not a technology name.
6. For systematic learning, route to `learning-plan`, choose a minimal representative set only from verified Features, recommend an order, and let the user adjust it.
7. Before starting, determine a stable human-readable project subject such as `GitLab`, then generate one meaningful Chinese Knowledge title for the complete topic, such as `GitLab CI-CD 学习` or `Merge Trains 原理与实践`. Query existing Knowledge outlines first. If this is a continuation of an existing `learning_topic`, pass its ID with `--knowledge-document-id`; otherwise pass the Chinese title with `--knowledge-title` and the subject with `--knowledge-subject`. The default path is `knowledge/engineering/<项目主体>/主题.md`, never `project-learning`. Then call `learning start`; this command creates the Case and Session and binds the Session to one primary Knowledge file; later checkpoints may attach peer topic files only through explicit knowledge routing. Do not hand-create Case, Session, or per-concept Knowledge files.
8. Treat every Core command as a required state transition. If `learning start` or any later checkpoint exits unsuccessfully, read the complete error, correct the payload, and retry before continuing the learning flow. Never silently abandon a failed persistence command or claim that state was saved.
9. A self-reported familiarity choice may calibrate teaching pace, but it is context only: never convert it directly into Evidence or Knowledge State.


## Knowledge 路由

学习过程中遇到当前 Feature 的小型前置缺口或用户“不懂的知识点”时，继续使用 `learning checkpoint`，但传 `knowledge_target: {"kind": "related_gap"}`；Core 会将它放入主文档的 `相关知识补充` H2 下。用户若明确要系统性学习一个独立知识大类（例如“虚拟机与裸金属”），必须先用 `knowledge query`/`knowledge find` 检查已有记录，再传 `knowledge_target: {"kind": "independent_topic", "name": "...", "category": "...", "aliases": [...]}`；找到则复用，找不到才创建同级 `learning_topic`，不要把该内容写入当前 Feature 的主流程，也不要为单个概念拆分文件。
