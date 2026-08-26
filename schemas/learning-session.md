# Learning Session runtime schema

Runtime JSON，允许跨 Claude Session。

```json
{
  "schema": "devmind.learning-session.v1",
  "id": "ls_xxx",
  "learning_case_id": "lc_xxx",
  "project_source_id": "ps_xxx",
  "status": "active",
  "current_stage": "feature_trace",
  "current_step": "AuthService.login",
  "claude_sessions": [
    {
      "session_id": "...",
      "transcript_path": "...",
      "started_at": "...",
      "ended_at": null,
      "reason": null
    }
  ],
  "coverage_ledger": [
    {
      "concept": "数据库事务",
      "knowledge_id": "kn_xxx",
      "stage": "practiced",
      "taught_summary": "事务把相关写入约束在同一个原子边界内。",
      "prerequisite_concepts": ["原子性"],
      "source_refs": [
        {"relative_path": "server/services/order.ts", "symbol": "createOrder"}
      ],
      "assessment": {
        "kind": "application",
        "result": "correct",
        "basis": "用户独立指出事务边界和失败影响。",
        "evidence_ids": ["ev_xxx"]
      }
    }
  ],
  "source_exposure": [
    {
      "relative_path": "server/services/order.ts",
      "symbol": "createOrder",
      "level": "excerpt_shown",
      "line_count": 24,
      "purpose": "说明事务边界"
    }
  ],
  "misconceptions": [],
  "pending_items": [],
  "last_checkpoint": null,
  "last_activity": "..."
}
```

`coverage_ledger` 是 Agent 实际教学内容和用户掌握判断的可审计运行记录；Knowledge、
Evidence 和 Learning Case 仍是规范资产。旧版 v1 Session 缺少这些字段时按空值读取，
但新的完成门槛要求在结束前补齐。
