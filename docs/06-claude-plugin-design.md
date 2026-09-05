# Claude Code Plugin 设计

## 1. 为什么使用 Plugin

DevMind 需要跨多个本地项目复用 Skills、Hooks 和知识 Vault，因此采用 Claude Code Plugin，而不是把 `.claude/` 配置复制到每个项目。

Skill 以 namespace 暴露，例如 `/devmind:learn`。

## 2. 用户入口

对外主入口只有四个：
- setup
- learn
- resume
- knowledge

内部 Skill 负责具体语义流程；入口 Skill 必须按需读取内部 Skill，而不是把全部规则复制进一个巨型 Prompt。

## 3. Skills 清单

### Public orchestrators
1. `setup`
2. `learn`
3. `resume`
4. `knowledge`

### Internal capabilities
5. `project-resolve`
6. `project-analyze`
7. `feature-discover`
8. `learning-plan`
9. `diagnose`
10. `feature-trace`
11. `prerequisite`
12. `learning-guide`
13. `learning-branch`
14. `practice`
15. `recall`
16. `evidence-capture`
17. `consolidate`
18. `knowledge-maintain`
19. `mode-control`

## 4. Hook 边界

`SessionStart` 只加载轻量状态；`SessionEnd` 只做 side effect。不要在 SessionEnd 依赖模型做 Knowledge Consolidation。
当前版本也不使用异步 Hook 直接写 Knowledge；普通教学通过不向用户播报的同步
`learning checkpoint` 完成。首次低分辨率功能地图和核心管理教学同样必须 checkpoint。Checkpoint 将与用户实际看到的内容一致的教学内容写入稳定 block，使用
revision/hash 保护冲突，并同步重建快速预览。未来后台化时，Hook 最多负责可靠入队，
不能成为并发文件写入器。

## 5. Progressive Disclosure

每个 Skill 只包含该职责需要的规则。共享 schema 通过 `references/` 或本项目 docs 引用；实现版插件应把 schema 摘要复制到插件 `references/`，避免每次读完整总设计。

## 6. 本地测试

所有 Skill 共享 `references/interaction-style.md`：Vault 笔记正文使用中文；可枚举问题采用字母选项；多题紧凑回复格式为 `a，a，acd`；真正需要展示推理的诊断题仍保留自由回答，避免选项泄露答案。

开发阶段：

```bash
claude --plugin-dir ./devmind
```

安装后通过 namespace 调用。
