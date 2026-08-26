# Python Core Contract

## 1. 原则

Core = deterministic operations only。所有需要推理的判断都留给 Skill/Agent。

## 2. 推荐命令接口

```bash
python3 scripts/devmind.py config get
python3 scripts/devmind.py config set-vault PATH [--obsidian]
python3 scripts/devmind.py vault init PATH
python3 scripts/devmind.py vault adopt PATH
python3 scripts/devmind.py structure sync
python3 scripts/devmind.py project resolve --cwd PATH
python3 scripts/devmind.py project register --json FILE
python3 scripts/devmind.py session create --json FILE
python3 scripts/devmind.py session update ID --json FILE
python3 scripts/devmind.py session active --cwd PATH
python3 scripts/devmind.py id new kn|ev|lc|ls|ps
python3 scripts/devmind.py registry upsert TYPE FILE
python3 scripts/devmind.py registry rebuild all
python3 scripts/devmind.py project analyze ID
python3 scripts/devmind.py project rebuild-registry
python3 scripts/devmind.py learning start --project-source-id ID --feature-id ID
python3 scripts/devmind.py case create --json FILE
python3 scripts/devmind.py evidence record --json FILE
python3 scripts/devmind.py knowledge consolidate --json FILE
python3 scripts/devmind.py knowledge query [TEXT]
python3 scripts/devmind.py schema validate --strict
python3 scripts/devmind.py hook session-start
python3 scripts/devmind.py hook session-end
```

完整参数与恢复命令见 `references/core-cli.md`。CLI 只依赖 Python 标准库；`DEVMIND_CONFIG_DIR` 可用于隔离测试配置。

## 3. 原子写入

所有 canonical mutation：
1. write temp file
2. fsync if practical
3. atomic rename
4. update registry

如果 registry 更新失败，不得丢失 canonical Markdown；registry 可重建。

## 4. Config

`~/.devmind/config.json`：

```json
{
  "schema_version": "devmind.config.v1",
  "vault_path": "/absolute/path",
  "obsidian": true
}
```

## 5. Hook session-start

stdin 读取 Claude hook JSON，解析 cwd，查找该 Project Source 的 paused/active Learning Case。stdout 只返回简短 context：

```text
DevMind: paused learning case lc_xxx "Create Order" exists for this workspace. Use /devmind:resume to continue.
```

不自动开始教学。

## 6. Hook session-end

快速完成：
- 若存在 active Learning Session：标记 paused；
- 记录 Claude `session_id`, `transcript_path`, `reason`, `last_activity`；
- 不读取/总结整个 transcript；
- 不触发 LLM。

必须在很短时间内完成。
