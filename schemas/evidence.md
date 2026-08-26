# Evidence schema

Evidence 为 Markdown canonical asset；frontmatter 保存结构，正文保存必要上下文。

```yaml
---
schema: devmind.evidence.v1
id: ev_<stable-id>
knowledge_id: kn_xxx
candidate_concept: null
learning_case_id: lc_xxx
project_source_id: ps_xxx
type: explanation | prediction | diagnosis | practice | reconstruction | transfer | misconception | question
signal: strong_positive | positive | uncertainty | negative | strong_negative
attribution: user | mixed | ai
freshness: current | stale
created_at: 2026-08-21T00:00:00Z
source:
  relative_path: src/order/service.ts
  symbol: createOrder
  lines: "82-110"
agent_assessment: "用户正确识别事务边界，且解释了部分成功风险。"
---
```

正文可包含：
- 学习上下文
- 用户表现（中文摘要或必要原话）
- 助手评估
- 验证方式

禁止因用户沉默创建 ability Evidence。

`knowledge_id` 与 `candidate_concept` 至少提供一个。正向能力 Evidence 必须是 `attribution: user`；AI/mixed authored work 不得产生 positive/strong_positive。
