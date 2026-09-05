# Knowledge 文档 Schema

```yaml
---
schema: devmind.knowledge.v1
id: kn_<stable-id>
name: GitLab CI-CD 学习
aliases:
  - GitLab CI/CD
category: engineering/GitLab
document_kind: learning_topic
content_revision: 1
managed_preview_hash: <sha256>
learning_session_ids:
  - ls_xxx
learning_blocks:
  - id: tb_xxx
    created_by_session_id: ls_xxx
    last_updated_by_session_id: ls_xxx
    concept: YAML 配置校验
    heading_path:
      - Pipeline 创建流程
      - 配置解析
      - YAML 校验
    preview_summary: GitLab 在创建 Pipeline 前校验配置，语法或结构错误会阻止创建。
    content_hash: <sha256>
    revision: 1
    source_commit: abc123
concept_progress:
  - learning_session_id: ls_xxx
    concept: YAML 配置校验
    heading_path:
      - Pipeline 创建流程
      - 配置解析
      - YAML 校验
    stage: explained
    visible_teaching_verified: true
    taught_summary: 已讲解配置校验的位置、输入和失败结果。
    assessment: null
state: unknown
confidence: low
last_verified: 2026-08-21T00:00:00Z
relations:
  prerequisites: []
  related: []
learned_from:
  - lc_xxx
evidence_ids: []
---
```

新 Learning Session 使用 `learning_topic` 文档。文件名由中文主题生成，例如
`GitLabCI-CD学习.md`，不包含随机 ID 或时间戳。正文按知识本身的层级组织：

```markdown
# GitLab CI-CD 学习

> 学习范围：Pipeline 创建流程
> 项目版本：`abc123`

## 快速预览

<!-- devmind:preview:start -->
- GitLab 在创建 Pipeline 前校验配置，语法或结构错误会阻止创建。
<!-- devmind:preview:end -->

## Pipeline 创建流程

### 配置解析

GitLab 读取并解析项目中的 CI/CD 配置。

#### YAML 校验

<!-- devmind:block:start id="tb_xxx" -->

配置语法或结构不合法时，Pipeline 会在创建阶段被阻止。

<!-- devmind:block:end -->

## Job 调度与执行

### 后台任务

后台 Worker 将耗时流程移出用户请求链路。
```

H2–H4 必须使用实际中文知识点名称。禁止用交互轮次、用户问题、AI 回答、
“知识点 1”或“Section 1”组织正文。内容通过 `learning checkpoint` 合并到已有
语义父级；零散理解缺口统一放在主文档的“相关知识补充”H2 下。用户要系统性
学习的新知识大类则创建/复用同级 `learning_topic` 文档，由 Session 同时挂接。“快速预览”由
`preview_summary` 自动生成，完整正文保存在稳定 teaching block 中。隐藏注释在常规
Markdown 阅读模式下不可见，用于精确追加、更新和冲突检测。

`concept_progress` 持续镜像每个概念的教学阶段、语义位置、可见教学校验、讲解摘要和
用户评估，因此仅阅读 Knowledge 文件也能知道本次学过什么、写在何处以及掌握判断；
它不是聊天记录。

旧版 `concept` Knowledge Node 继续兼容读取，其固定“核心知识/工程应用”等章节
保持不变；迁移必须显式执行并保留旧文件。
