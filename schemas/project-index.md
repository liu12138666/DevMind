# Project Index schema

Project Index 是可删除重建的 JSON cache，不是 Knowledge canonical asset。

```json
{
  "schema": "devmind.project-index.v1",
  "analyzer_version": "devmind.analyzer.v1",
  "project_source_id": "ps_xxx",
  "root": "/absolute/project/path",
  "analyzed_commit": "abc123",
  "structure": {
    "file_count": 120,
    "truncated": false,
    "top_level": ["server", "web"],
    "files": ["server/routes/orders.ts"]
  },
  "major_modules": [],
  "stack_facts": {},
  "feature_inventory": [
    {
      "id": "feature_xxx",
      "name": "POST /orders",
      "status": "verified",
      "learning_value": "high",
      "evidence": [
        {"relative_path": "server/routes/orders.ts", "kind": "api_route"},
        {"relative_path": "server/services/order-service.ts", "kind": "service"}
      ]
    }
  ],
  "analysis_limitations": []
}
```

`verified` Feature 至少需要两个真实文件、两个 production evidence kinds。只有文档声明的 Feature 必须是 `documented_unverified`。
