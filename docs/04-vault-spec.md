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
