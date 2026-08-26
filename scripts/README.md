# Scripts

`devmind.py` is the portable command-line entrypoint for deterministic core
operations. It uses only Python's standard library.

Examples:

```bash
python3 scripts/devmind.py id new kn
python3 scripts/devmind.py vault init /path/to/DevMindVault
python3 scripts/devmind.py config set-vault /path/to/DevMindVault
python3 scripts/devmind.py structure sync
python3 scripts/devmind.py registry rebuild all
```

Session hooks call the same entrypoint and perform only fast, model-free state
transitions. `SessionEnd` never reads the transcript body or consolidates
knowledge.

`install-user.sh` 将当前仓库注册为本地 Marketplace，并以用户级作用域安装或更新 DevMind。安装后可以从任意项目目录直接运行 `claude`，无需再传 `--plugin-dir`：

```bash
./scripts/install-user.sh
```

For isolated tests, `--config-dir PATH` or the `DEVMIND_CONFIG_DIR` environment
variable overrides `~/.devmind`.
