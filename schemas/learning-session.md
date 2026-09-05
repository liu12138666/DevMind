# Learning Session runtime schema

Runtime JSON，允许跨 Claude Session。

```json
{
  "schema": "devmind.learning-session.v1",
  "id": "ls_xxx",
  "learning_case_id": "lc_xxx",
  "project_source_id": "ps_xxx",
  "knowledge_document_id": "kn_xxx",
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
      "heading_path": ["订单创建流程", "数据一致性", "数据库事务"],
      "block_ids": ["tb_xxx"],
      "stage": "practiced",
      "taught_summary": "事务把相关写入约束在同一个原子边界内。",
      "preview_summary": "事务保证一组相关写入全部成功或全部失败。",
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

`knowledge_document_id` 是本次 Session 唯一写入目标；全部 `coverage_ledger` 项必须
使用该 ID，并以 `heading_path` 指向文档中的语义位置。后续继续同一主题时，新的
Session 可以显式复用已有主题文档，但每个 Session 仍只有一个写入目标。

`coverage_ledger` 是 Agent 实际教学内容和用户掌握判断的可审计运行记录；Knowledge、
Evidence 和 Learning Case 仍是规范资产。旧版 v1 Session 缺少这些字段时按空值读取，
必须通过显式迁移补齐，不能自动删除或覆盖原有 Knowledge 文件。

`block_ids` 把覆盖项关联到 Knowledge 正文中的完整教学单元。新增教学创建新 block；
修正既有内容使用 block ID、内容 hash 和文档 revision，避免短摘要或陈旧写入覆盖正文。
