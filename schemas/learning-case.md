# Learning Case schema

```yaml
---
schema: devmind.learning-case.v1
id: lc_<stable-id>
name: 创建订单并扣减库存
project_source_id: ps_xxx
source_commit: abc123
status: planned | active | paused | completed | abandoned
mode: learning | assist
scope:
  original:
    - create-order-flow
  expanded: []
feature_evidence:
  - src/pages/order.tsx
  - src/api/order.ts
  - src/services/order.ts
knowledge_ids:
  - kn_transaction_xxx
  - kn_idempotency_xxx
created_at: 2026-08-21T00:00:00Z
updated_at: 2026-08-21T00:00:00Z
---
```

Body:
- 学习目标
- 低分辨率功能图
- 已验证功能链路
- 重要文件与符号
- 关键工程决策
- 已学知识
- 学习覆盖与掌握情况
- 我的重建
- 实践
- 待补缺口
- 证据链接

“学习覆盖与掌握情况”由完成流程从 Learning Session 覆盖记录生成，包含每个知识点的
已讲内容、教学阶段、掌握判断、判断依据和 Knowledge ID。`已讲解` 不等于用户已经掌握。
