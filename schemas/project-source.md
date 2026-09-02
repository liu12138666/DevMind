# Project Source schema

```json
{
  "schema": "devmind.project-source.v1",
  "id": "ps_xxx",
  "type": "git",
  "path": "/Users/me/code/project",
  "display_name": "GitLab",
  "knowledge_subject": "GitLab",
  "remote": "https://github.com/org/repo.git",
  "first_seen": "...",
  "last_seen": "...",
  "last_analyzed_commit": "abc123"
}
```

`project_source_id` 只标记代码来源，不表示用户学习目标。`knowledge_subject` 是用于
`knowledge/engineering/<项目主体>/` 人类导航目录的稳定显示名称；未显式设置时使用
Project Source 的 `display_name`。
