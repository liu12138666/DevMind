#!/bin/sh

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PLUGIN_ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
PLUGIN_ID="devmind@devmind"

if ! command -v claude >/dev/null 2>&1; then
  echo "错误：未找到 claude 命令，请先安装 Claude Code。" >&2
  exit 1
fi

echo "正在注册 DevMind 本地 Marketplace……"
claude plugin marketplace add "$PLUGIN_ROOT" --scope user

if claude plugin list --json | python3 -c '
import json
import sys

plugins = json.load(sys.stdin)
installed = any(
    item.get("id") == "devmind@devmind"
    or (item.get("name") == "devmind" and item.get("marketplace") == "devmind")
    for item in plugins
)
raise SystemExit(0 if installed else 1)
'; then
  echo "正在更新 DevMind 用户级插件……"
  claude plugin update "$PLUGIN_ID" --scope user
else
  echo "正在安装 DevMind 用户级插件……"
  claude plugin install "$PLUGIN_ID" --scope user
fi

echo "安装完成。以后可在任意项目目录直接运行 claude，然后使用 /devmind:learn。"
echo "若当前 Claude Code 会话已经打开，请执行 /reload-plugins。"
