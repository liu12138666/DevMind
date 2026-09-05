# Vault 规范

## 1. 默认结构

```text
DevMindVault/
├── knowledge/
│   ├── fundamentals/
│   ├── frontend/
│   ├── backend/
│   ├── ai/
│   └── engineering/
├── cases/
├── evidence/
├── learning/
│   └── sessions/
└── .devmind/
    ├── knowledge-structure.md
    ├── knowledge-registry.json
    ├── case-registry.json
    ├── evidence-registry.json
    ├── projects/
    └── state/
```

## 2. Default Taxonomy

它只是默认导航，不是硬编码 schema。

Agent 可自动创建普通子目录，例如：

```text
backend/database/mysql/
ai/rag/vector-search/
engineering/GitLab/
```

Agent 想创建新的一级分类（如 `security/`）必须先询问用户。

用户手动创建一级目录无需审批；下一次结构检查自动同步。

## 3. knowledge-structure.md

记录 Vault 的当前知识目录树，供 Agent 低成本读取并选择落盘位置。

每次 Knowledge mutation 前执行轻量结构一致性检查；实际目录发生变化时同步该文件。

## 4. Obsidian 兼容

有 Obsidian 时使用：
- YAML frontmatter
- `[[Wiki Links]]`
- 可选 MOC / Graph / Canvas（v1 不要求自动 Canvas）

无 Obsidian 时所有内容仍为普通 Markdown；实现应避免把核心语义依赖于 Obsidian 专有数据库。

## 5. 笔记语言

Knowledge、Evidence、Learning Case 和知识结构索引的人类可读标题与正文使用简体中文。专业名词可保留英文，例如 Transformer 模型、Vue 框架、CI/CD；代码、命令、路径、符号、结构化字段和必要原文保持原样。稳定 schema 字段与枚举值不因本地化而改变。

## 6. Knowledge 文档组织

- 一个新 Learning Session 绑定一个主主题 Knowledge 文件；零散补充进入主文档的“相关知识补充”小节；系统性新主题先查找并复用，找不到才新建同级 `learning_topic`；同一主题的后续 Session 可显式复用。
- 项目学习默认进入 `knowledge/engineering/<项目主体>/`，例如 `knowledge/engineering/GitLab/`；不得使用含义不明确的 `project-learning` 目录。
- 文件名由实际中文主题生成，例如 `Git版本控制学习.md`，不得把 ID 或时间戳作为主要文件名。
- 一级标题是核心主题，二至四级标题是实际中文知识模块、知识点和子知识点。
- 新内容优先合并到已有语义父级；禁止用交互次数、用户问题、AI 回答或知识点编号组织。
- Knowledge 是整理后的连续学习笔记，不是 transcript。对话原文仅作为来源，不直接复制为正文。
- 文档顶部的“快速预览”由各 teaching block 的知识结论生成；正文 block 保存用户实际看到的完整学习内容，允许优化排版但不得压缩为摘要。
- 源码路径、符号和 commit 在相关知识段落中就近标注，不生成独立“源码索引”。
- `<!-- devmind:preview:* -->` 与 `<!-- devmind:block:* -->` 是阅读模式不可见的受控边界。Core 只精确更新受控区域并保留标记外的用户内容；检测到受控内容被手工修改时必须停止覆盖并先合并。
- teaching block 内的 Markdown 标题属于该教学内容，不参与 Knowledge 文档目录解析，也不能成为后续 block 的插入锚点；`teaching_markdown` 与用户实际看到的内容必须一致，不能借 Knowledge 补写隐藏详解。
