# 数据模型与状态规则

## 1. ID

稳定 ID 前缀：
- `kn_` Knowledge Node
- `ev_` Evidence
- `lc_` Learning Case
- `ls_` Learning Session runtime
- `ps_` Project Source
- `tb_` Knowledge teaching block

推荐 UUIDv7 或 ULID。文件移动不得改变 ID。

## 2. Knowledge State

```text
unknown
exposed
understanding
applying
mastered
```

Confidence：
```text
low | medium | high
```

### 2.1 晋级指导

`exposed`：至少有可靠接触 Evidence，但无理解证明。

`understanding`：能够用自己的语言解释、预测或关联当前工程场景；通常需要不止一个互补 Evidence，避免单题误判。

`applying`：用户本人做出关键实现/诊断决策，并能完成或准确规划真实修改；AI 代写不计。

`mastered`：至少跨两个独立场景/项目存在 applying/transfer Evidence，其中至少一次能在陌生上下文主动迁移；必须 high confidence；单项目禁止 mastered。

### 2.2 降级

弱矛盾信号 → 先降低 confidence。

重复矛盾或一次经过验证的重大 misconception → 可以降低 state。

Mastered 也允许降级。

### 2.3 Staleness

Evidence 永久保存。旧 Evidence 可标 `stale`；stale 降低当前判断权重，但不删除历史。

## 3. Evidence Strength

推荐语义等级，不使用伪精确数值：

```text
strong_positive
positive
uncertainty
negative
strong_negative
```

注意：
- 用户主动正确指出设计问题：strong_positive。
- 用户正确解释：positive。
- “给我讲 HTTP”或深度问题：uncertainty，需进一步判断具体缺口。
- 明确错误断言：negative。
- 经过验证仍坚持错误且影响实现：strong_negative。
- 沉默：不创建能力 Evidence。

## 4. Canonical 与 Runtime

Canonical user assets：Knowledge / Evidence / Cases（Markdown）。新 Session 将所有已学
概念写入主 `learning_topic` 或显式挂接的同级 `learning_topic` Knowledge 文档；`knowledge_document_id` 是主写入目标，`knowledge_document_ids` 保存 Session 已挂接文档，覆盖项使用 `heading_path` 指向对应文档中的 H2–H4 语义位置。Knowledge frontmatter 的
`concept_progress` 同步保存每个概念的教学阶段、摘要与评估结果，使单个文件同时具备
完整知识结构和可审计掌握信息，而正文不需要退化为聊天记录。

`learning_blocks` 为每个完整教学单元保存稳定 `tb_*` ID、标题路径、快速预览摘要、
正文 hash、来源 commit 和 block revision。正文使用不可见 HTML 注释标记 block 边界；
`content_revision` 防止陈旧 Agent 写入，正文 hash 防止用户手工修改被静默覆盖。

Runtime/index：Sessions / Project Index / Registries（JSON/Markdown，可重建或恢复）。

同一主题的后续 Session 可以显式复用既有 `learning_topic` 文档，因此约束是“每个
Session 有一个主 Knowledge 写入目标，也可以显式挂接多个独立主题”，而不是“每个 Knowledge 只能属于一个 Session”。
旧版多节点 Session 仅通过显式迁移转换，原文件必须保留。
