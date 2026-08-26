# Skill Map

```text
setup
 └─ knowledge-maintain

learn
 ├─ project-resolve
 ├─ project-analyze
 ├─ feature-discover
 ├─ learning-plan
 └─ learning-guide
      ├─ diagnose
      ├─ feature-trace
      ├─ prerequisite
      ├─ learning-branch
      ├─ mode-control
      ├─ practice
      ├─ recall
      ├─ evidence-capture
      └─ consolidate
           └─ knowledge-maintain

resume
 └─ learning-guide

knowledge
 └─ knowledge-maintain (read/query only)
```

## 调用原则

- Public orchestrator 负责用户体验和路由。
- Internal Skill 保持单一职责。
- Evidence 写入只能通过 `evidence-capture` 的规则。
- Canonical Knowledge mutation 只能通过 `consolidate` + `knowledge-maintain`。
- Project Feature 判断只能通过 `feature-discover` 的 evidence-backed contract。
