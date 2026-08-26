"""Fast, model-free Claude Code lifecycle hook handlers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .config import get_config
from .learning_state import audit_session_integrity
from .session import active_for_cwd, case_name, pause_session, paused_for_cwd


def session_start(event: dict[str, Any]) -> str | None:
    config = get_config(required=False)
    cwd = event.get("cwd")
    if config is None or not isinstance(cwd, str) or not Path(cwd).is_dir():
        return None
    paused = paused_for_cwd(config.vault, cwd)
    session = paused[0] if paused else active_for_cwd(config.vault, cwd)
    if session is None:
        return None
    name = case_name(config.vault, session["learning_case_id"])
    integrity = audit_session_integrity(config.vault, session["id"])
    if not integrity["valid"]:
        return (
            f'DevMind：检测到学习会话 {session["id"]}（案例 {session["learning_case_id"]}）的引用完整性异常：'
            f'{"；".join(integrity["errors"][:2])}。请使用 /devmind:resume 查看并修复后再继续。'
        )
    drift = "项目代码版本已有变化，恢复时需要先核对差异。" if integrity["source_drift"] else ""
    return (
        f'DevMind：当前工作区存在状态为 {session["status"]} 的学习案例 '
        f'{session["learning_case_id"]}“{name}”。{drift}使用 /devmind:resume 继续学习。'
    )


def session_end(event: dict[str, Any]) -> dict[str, Any] | None:
    config = get_config(required=False)
    cwd = event.get("cwd")
    if config is None or not isinstance(cwd, str) or not Path(cwd).is_dir():
        return None
    session = active_for_cwd(config.vault, cwd)
    if session is None:
        return None
    return pause_session(
        config.vault,
        session["id"],
        claude_session_id=_optional_string(event.get("session_id")),
        transcript_path=_optional_string(event.get("transcript_path")),
        reason=_optional_string(event.get("reason")),
    )


def _optional_string(value: Any) -> str | None:
    return value if isinstance(value, str) else None
