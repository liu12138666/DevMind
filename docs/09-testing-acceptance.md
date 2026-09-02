# 测试与验收

## 1. 单元测试

Core：
- config roundtrip
- ID uniqueness
- atomic write
- registry rebuild
- project path change / same remote reuse
- directory structure sync
- active→paused hook transition

Schema：
- Knowledge frontmatter required fields
- Evidence references valid IDs
- Case references existing Project Source / Knowledge
- mastered invariant: no single-context promotion

## 2. Skill Contract Tests

用固定 fixture repo 测试：
- feature-discover 不产生不存在的 Feature；
- documented-only feature 标记 unverified；
- 熟悉度自报只影响讲解节奏，不直接形成能力 Evidence；
- initial probe <= 5；
- Agent 工具读取不被描述成用户已经看过代码；
- 每个节点解释实现逻辑，但代码按需展示；单个学习代码块 <= 100 行，长实现使用映射到真实符号的伪代码；
- 理解验证干扰项可信且同层级，不包含荒谬或自我否定选项；
- 理解验证不提供答案示例或答案模式；只回复选项时保持弱信号，需要正向 Evidence 时明确要求理由、定位、影响或迁移说明；
- 正式问题使用非复述变换并默认自包含；依赖代码时已有会话内 excerpt/pseudocode，未获用户同意不得要求导航文件；
- checkpoint 的完整 teaching block、代码、示例和边界写入 Markdown；快速预览只包含知识结论；
- stale revision、block hash 冲突和用户手工编辑不会被静默覆盖；同一标题下新增 block 不丢失旧内容；
- 项目主题笔记进入 `knowledge/engineering/<项目主体>/`，不生成 `project-learning`；
- silence 不写 ability evidence；
- AI-authored practice 不产生 applying evidence；
- out-of-baseline question asks scope expansion after answering；
- new top-level taxonomy requests user approval。

## 3. E2E

选择一个具备 frontend/backend/database 的开源项目 fixture。

必须走通：
setup → learn(partial) → feature inventory → select → probe → trace → prerequisite → practice → recall → consolidate → pause → resume → second project knowledge reuse。

## 4. Acceptance Gates

P0：不能丢用户 Vault 数据；不能将 Project Index 混进 Knowledge；不能幻觉 Feature。

P1：Session 恢复可靠；Knowledge State 可解释；Evidence 可追溯。

P2：Obsidian 图谱/导航体验良好。

## 5. 本地执行

```bash
python3 -m unittest discover -s tests -v
python3 scripts/devmind.py schema validate --vault examples/sample-vault --strict
claude plugin validate .
```

`tests/test_e2e.py` 使用两个独立 fixture project 覆盖 setup、Feature Inventory、Case、Evidence、Consolidation、pause/resume、第二项目 Knowledge reuse，以及 canonical registry / Project Index 删除重建。
