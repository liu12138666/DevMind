# 后台无感写入 Knowledge 的架构分析

## 1. 结论

“前台回答 + 后台整理 Knowledge”在 Claude Code 能力层面可行，但当前 DevMind 架构
不适合让后台 Agent 直接并发修改规范 Markdown。当前版本不实现异步 Agent、队列或
后台 Hook 写入，只采用一次静默的同步 `learning checkpoint`：用户看到正常讲解，
Agent 在同一轮内部把**已经展示给用户的教学内容**写入稳定 block，并从独立知识结论更新快速
预览，不播报日常保存状态。Knowledge 可以同时提供完整知识点记录和快速预览，但不得出现
“Agent 没讲、Knowledge 才补充”的隐藏教学内容。文档 revision 和 block hash 负责同步冲突保护。

若未来确实需要让用户先看到回复、写入随后完成，推荐引入“持久化事件队列 + 单写者
Worker”，而不是直接启动一个后台子 Agent 写文件。

## 2. Claude Code 能力边界

- Claude Code 的 command Hook 支持 `async: true`，启动后立即返回，不阻塞当前流程。
- 异步 Hook 的输出只能在后续对话轮次送回，系统不会为重复触发自动去重，每次触发
  都会创建独立后台进程。
- Agent Hook 仍是实验能力；官方建议生产环境优先使用 command Hook。
- 后台 subagent 可以并行运行，但非 fork 子 Agent 默认使用隔离上下文，且权限请求、
  会话生命周期和结果回传仍可能影响用户体验。

能力依据：
[Claude Code Hooks 参考](https://code.claude.com/docs/en/hooks)、
[Claude Code Subagents 参考](https://code.claude.com/docs/en/sub-agents)。

## 3. 方案比较

| 方案 | 是否阻塞前台 | 上下文完整性 | 写入冲突 | 失败恢复 | 结论 |
| --- | --- | --- | --- | --- | --- |
| 当前同步组合检查点 | 会占用本轮少量时间 | 最完整 | 单流程下低 | 错误立即可见并重试 | 当前推荐 |
| 异步 command Hook 直接写文件 | 不阻塞 | 需要自行打包 | 多进程易丢更新 | 无内建去重 | 不推荐 |
| 后台 subagent 直接写文件 | 不阻塞回答 | 需显式传递或 fork | 多 Agent 易冲突 | 生命周期复杂 | 不推荐作为规范写入器 |
| Agent Hook 直接整理 | 可异步 | 取决于 Prompt | 同样有并发风险 | 实验能力 | 不用于生产 |
| Hook 入队 + 单写者 Worker | 不阻塞 | 事件显式携带 | 可串行化 | 可重试、可恢复 | 未来推荐 |

## 4. 推荐的异步数据流

```text
前台 Agent
  ├─ 正常生成中文讲解
  └─ 提交 LearningEvent
          │
          ▼
     本地持久化队列
          │
          ▼
   单写者 Knowledge Worker
          │
          ├─ 语义整理与标题路径选择
          ├─ 版本检查 / 幂等检查
          └─ 原子更新目标 Knowledge
```

异步 Hook 只适合作为“把已结构化事件放入持久化队列”的触发器。它不应直接读取完整
transcript 后自主修改 Markdown，也不应同时承担语义推理、并发控制和失败恢复。

## 5. 一致性设计

### 对话上下文

前台提交的事件必须自包含，至少包括：`session_id`、`knowledge_document_id`、单调递增
`sequence`、概念、候选 `heading_path`、完整 `teaching_markdown`、与其完全一致的
`visible_teaching_markdown`、`preview_summary`、来源位置、源码接触层级和用户回答归因。
`teaching_markdown` 是用户本轮实际看到的内容，不是后台另写的一份详解；Worker 不依赖
稍后可能已经不可访问的聊天上下文。

### 主文档与路由绑定

`Learning Session.knowledge_document_id` 是主路由键，`knowledge_document_ids` 保存已挂接目标。
零散理解缺口路由到主文档的“相关知识补充”；系统性新主题先查找并复用，或创建同级
`learning_topic` 后挂接当前 Session。明确继续已有主题时，新 Session 可绑定同一个文档。

### 并发写入

按 `knowledge_document_id` 串行消费。文档 metadata 增加 `revision`，Worker 使用
“读取 revision → 生成变更 → 比较并交换”或文件锁；revision 不一致时重新读取、重新
合并，禁止最后写入者静默覆盖前一个更新。

### 幂等与顺序

事件 ID 使用 `session_id + sequence` 或稳定 UUID。Worker 保存已消费事件 ID；重复
事件直接确认。每个 Session 按 sequence 提交，发现缺号时等待或进入修复队列，避免
后学内容先于前置内容写入。

### 失败隔离与恢复

前台回答不等待 Worker。队列条目保存 `pending/running/retry/dead_letter/completed`、
尝试次数和最后错误。失败使用指数退避；超过阈值进入 dead-letter，但不影响聊天。
Session 恢复与 Case 完成前执行一次同步 flush/audit，确保仍待处理的事件可重试，且
Knowledge、coverage、Evidence 的引用完整。

## 6. 风险与维护成本

- 多一个长期 Worker、队列格式、锁和迁移机制；安装、升级、卸载都更复杂。
- LLM 语义整理不天然幂等，同一事件重试可能选择不同标题路径，需要稳定输入和合并规则。
- 用户在 Obsidian 中手工修改文件会与 Worker 竞争，必须通过 revision 或三方合并保护。
- “回答已显示但知识尚未落盘”引入最终一致性；完成、退出和恢复都要处理未完成任务。
- 异步失败若完全无提示会长期漏记；需要聚合健康状态，而不是每轮播报。

## 7. 当前推荐实施顺序

1. 先稳定本次已经实现的单文档模型、组合检查点、评估自动 Evidence 和严格错误重试。
2. 首次低分辨率功能地图和“Git 仓库核心管理”等基础教学也必须立即 checkpoint，不能只记录后续深入实现。
3. 同一 teaching block 内的 Markdown 标题视为内容，插入后续 block 时不得把它们当作文档标题。
2. 收集同步检查点的实际耗时；如果写入通常很快，保持该简单方案。
3. 只有确认延迟明显影响用户体验后，再实现本地 durable queue 与单写者 Worker。
4. 首个异步版本先让前台 Agent完成语义提取、Worker 只做确定性合并；不要一开始就在
   Worker 中再运行后台 LLM。
5. 稳定后才评估是否把语义整理移入独立 Agent，并保留同步 flush/audit 作为完成门槛。

因此，本次暂不实现真正的后台无感写入是有意的风险控制，而不是能力不可用。当前的
静默同步组合检查点已经消除日常保存提示，同时保持即时错误反馈和最小维护成本。
