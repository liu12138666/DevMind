# DevMind 示例 Vault

这是一个最小且用户可直接阅读的 Vault 示例。`knowledge/` 保存规范 Markdown；
`.devmind/knowledge-structure.md` 是可重建的路由索引。

示例有意省略注册表，以说明它们可以重建：

```bash
python3 scripts/devmind.py registry rebuild all --vault examples/sample-vault
python3 scripts/devmind.py schema validate --vault examples/sample-vault --strict
```
