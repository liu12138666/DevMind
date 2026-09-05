# DevMind v1 开发任务拆分

以下顺序适合直接交给 Coding Agent 执行。

## Milestone 1 — Plugin Skeleton

- 创建 `.claude-plugin/plugin.json`
- 建 `skills/`, `hooks/`, `scripts/`, `devmind_core/`, `references/`
- 加 `setup` Skill
- 支持 `claude --plugin-dir ./devmind`

验收：`/devmind:setup` 可被发现。

## Milestone 2 — Vault Core

- config
- vault init/adopt
- stable ID
- atomic writer
- registries
- knowledge-structure sync

验收：能初始化 Vault、用户手动增目录后能同步。

## Milestone 3 — Project Source + Runtime Session

- Git root/remote resolve
- Project Source register
- Learning Session state machine
- SessionStart/SessionEnd hooks

验收：关闭 Claude 后 active session → paused；重新启动提示可恢复。

## Milestone 4 — Project Analyze / Feature Discovery

- structure scan strategy
- evidence-backed feature schema
- Project Index
- all-feature inventory + Learning Value ordering
- system coverage plan

验收：fixture repo 不出现不存在的 Feature。

## Milestone 5 — Learning Engine

- Initial Probe
- Feature Trace
- Continuous Diagnosis
- Depth Budget
- Modern Full-stack Baseline (incl. AI)
- MVPK
- Branch / Scope Expansion

验收：能完整学习一个跨前后端 Feature。

## Milestone 6 — Practice / Recall / Evidence

- Learning vs Assist mode
- practice generation
- reconstruction/transfer
- incremental evidence

验收：AI 代写不产生 applying；用户正确迁移产生 positive/strong positive evidence。

## Milestone 7 — Consolidation / Knowledge Query

- 主题 Knowledge 文档 create/reuse（早期“一概念一文件”设计已由 v1.4.0 替代）
- duplicate search before create
- state/confidence transition
- 中文语义标题层级与会话内增量合并
- knowledge query

验收：每个 Session 有一个主 Knowledge 写入目标，并能将系统性独立主题显式挂接为同级文档；第二个项目能复用已有主题文档和状态。

## Milestone 8 — Hardening

- schema validation
- recovery
- tests
- docs
- sample vault
- packaging/release

## Definition of Done

通过 `docs/09-testing-acceptance.md` 中 v1 E2E；所有 canonical data 都是可读 Markdown，Project Index 删除后可重建。

## Implementation Status — 2026-08-26

- Milestone 1：插件目录与 `/devmind:setup` 发现已由源码目录和发布 ZIP 实际加载验证。
- Milestone 2：config、Vault init/adopt、stable ID、atomic writer、registry rebuild、knowledge structure sync 已实现。
- Milestone 3：Git/非 Git Project Source、remote/path reuse、Learning Session 与 SessionStart/SessionEnd Hook 已实现。
- Milestone 4：可重建 Project Index、保守 Feature discovery、证据路径校验、完整 inventory 排序与系统覆盖 Skill 已实现。
- Milestone 5–7：学习状态机 Skills、MVPK/branch/mode/practice/recall、immutable Evidence、Knowledge consolidation/query 与跨项目状态复用已实现。
- Milestone 8：全 Vault schema/reference validation、recovery、sample Vault、deterministic plugin ZIP、contract/integration/E2E tests 与文档已实现。
- 学习真实性加固：已实现增量教学覆盖、源码接触层级、问题前置门槛、来源支撑判分、完整恢复上下文和严格 Case 完成门槛。

验收命令见 `docs/09-testing-acceptance.md`；完整双项目流程由 `tests/test_e2e.py` 覆盖。
