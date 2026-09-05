# DevMind v1 系统架构

## 1. 架构总览

```text
┌────────────────────────────────────────────┐
│                 Claude Code                │
│     /devmind:setup / learn / resume       │
└─────────────────────┬──────────────────────┘
                      │
                DevMind Plugin
                      │
       ┌──────────────┼──────────────┐
       │              │              │
     Skills          Hooks       References
       │              │
       └───────┬──────┘
               ↓
      Deterministic Python Core
               │
       ┌───────┼─────────┐
       ↓       ↓         ↓
   Project   Runtime    Vault
    Index     State    Markdown
```

## 2. 职责边界

### Claude / Skills
负责所有需要语义理解和教学判断的工作：
- 识别真实 Feature；
- 判断代码执行链；
- Learning Value 排序；
- 选择 Representative Cases；
- 生成 Initial Probe；
- 诊断 Knowledge State；
- 判断 prerequisite 和 Depth；
- 解释、提示、Practice、Recall；
- Consolidation 时综合 Evidence。

### Python Core
只负责确定性操作：
- 读取/写入 `~/.devmind/config.json`；
- 初始化 Vault；
- stable ID；
- Project Source 注册；
- Session state；
- 为每个新 Learning Session 创建或绑定主主题 Knowledge 文档，并支持显式挂接同级独立知识主题；
- 按语义标题路径追加或精确更新完整 teaching block，重建快速预览，并同步覆盖与源码接触记录；
- 使用文档 revision、block hash 和不可见边界保护用户手工编辑；
- atomic write；
- registry 更新；
- 目录扫描与 `knowledge-structure.md` 同步；
- Markdown frontmatter 基础校验；
- Hook 事件机械处理。

Core 不判断“用户是否理解 Transaction”。

### Hooks
只做生命周期适配：
- SessionStart：发现 paused case 并把最小上下文提供给 Claude。
- SessionEnd：快速标记 active case 为 paused，记录 `session_id/transcript_path/reason`。

当前版本不得把 Knowledge 语义整理行为写进 Hook。学习中的组合检查点由前台 Agent
静默调用 Core 完成；后台无感写入的可行性与推荐演进方案见
`12-background-knowledge-writing-analysis.md`。

## 3. Plugin 目录

```text
devmind/
├── .claude-plugin/
│   └── plugin.json
├── skills/
│   ├── setup/SKILL.md
│   ├── learn/SKILL.md
│   ├── resume/SKILL.md
│   ├── knowledge/SKILL.md
│   └── ... internal skills
├── hooks/
│   └── hooks.json
├── scripts/
│   └── devmind.py
├── devmind_core/
│   ├── config.py
│   ├── vault.py
│   ├── project.py
│   ├── session.py
│   ├── registry.py
│   └── atomic.py
└── references/
```

Claude Code Plugin 的 `skills/`、`hooks/` 位于插件根目录；`.claude-plugin/` 中只放 manifest。

## 4. 全局配置与 Vault 分离

```text
~/.devmind/config.json     # 产品配置

/Users/.../MyDevMindVault  # 用户知识资产
```

插件源码不是 Vault；Vault 不是插件缓存。

## 5. Source Context 与 Learning Asset 分离

`Project Source` 保存项目身份和索引，不等于学习内容。

```text
Project Source ── provides context ──> Learning Case
                                      │
                                      ├──> Learning Session ──> primary + routed Knowledge documents
                                      └──> Evidence ──────────> Knowledge
```

## 6. 可移植性

v1 Claude Code first，但 Skill 使用 Agent Skills 风格 `SKILL.md`，Core 不依赖 Claude 私有运行时。未来可增加 Codex/Cursor adapter，而不迁移 Vault。
