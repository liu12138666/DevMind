"""Learning Session runtime state independent from Claude sessions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .atomic import atomic_write_json
from .errors import DevMindError
from .ids import new_id
from .markdown import update_markdown
from .project import find_project, resolve_project
from .registry import upsert_registry
from .util import absolute_path, utc_now


SESSION_SCHEMA = "devmind.learning-session.v1"
SESSION_STATUSES = {"active", "paused", "completed", "abandoned"}
SESSION_TRANSITIONS = {
    "active": {"active", "paused", "completed", "abandoned"},
    "paused": {"paused", "active", "completed", "abandoned"},
    "completed": {"completed"},
    "abandoned": {"abandoned"},
}

SESSION_RUNTIME_DEFAULTS = {
    "knowledge_document_id": None,
    "knowledge_document_ids": [],
    "coverage_ledger": [],
    "source_exposure": [],
    "misconceptions": [],
    "pending_items": [],
    "last_checkpoint": None,
}


def create_session(vault: str | Path, data: dict[str, Any]) -> dict[str, Any]:
    root = absolute_path(vault)
    _validate_reference(data, "learning_case_id", "lc_")
    _validate_reference(data, "project_source_id", "ps_")
    session_id = data.get("id") or new_id("ls")
    if not isinstance(session_id, str) or not session_id.startswith("ls_"):
        raise DevMindError("Learning Session id must start with 'ls_'")
    now = utc_now()
    session = {
        "schema": SESSION_SCHEMA,
        "id": session_id,
        "learning_case_id": data["learning_case_id"],
        "project_source_id": data["project_source_id"],
        "status": data.get("status", "active"),
        "current_stage": data.get("current_stage", "low_resolution_map"),
        "current_step": data.get("current_step"),
        "claude_sessions": data.get("claude_sessions", []),
        "knowledge_document_id": data.get("knowledge_document_id"),
        "knowledge_document_ids": data.get("knowledge_document_ids")
        or ([data["knowledge_document_id"]] if data.get("knowledge_document_id") else []),
        "coverage_ledger": data.get("coverage_ledger", []),
        "source_exposure": data.get("source_exposure", []),
        "misconceptions": data.get("misconceptions", []),
        "pending_items": data.get("pending_items", []),
        "last_checkpoint": data.get("last_checkpoint"),
        "last_activity": data.get("last_activity", now),
    }
    _validate_session(session)
    if session["status"] == "active":
        conflicts = [
            item
            for item in list_sessions(root, project_source_id=session["project_source_id"])
            if item["status"] == "active" and item["id"] != session_id
        ]
        if conflicts:
            raise DevMindError(
                f"Project Source already has active Learning Session {conflicts[0]['id']}"
            )
    atomic_write_json(_session_path(root, session_id), session)
    _update_case_status(root, session["learning_case_id"], session["status"])
    return session


def get_session(vault: str | Path, session_id: str) -> dict[str, Any]:
    path = _session_path(absolute_path(vault), session_id)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise DevMindError(f"unknown Learning Session: {session_id}") from exc
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DevMindError(f"cannot read Learning Session {path}: {exc}") from exc
    normalized = _with_runtime_defaults(data)
    _validate_session(normalized)
    return normalized


def update_session(vault: str | Path, session_id: str, updates: dict[str, Any]) -> dict[str, Any]:
    root = absolute_path(vault)
    session = get_session(root, session_id)
    previous_status = session["status"]
    immutable = {"schema", "id", "learning_case_id", "project_source_id"}
    forbidden = immutable.intersection(updates)
    if forbidden:
        raise DevMindError(f"cannot update immutable session fields: {', '.join(sorted(forbidden))}")
    if (
        session.get("knowledge_document_id") is not None
        and "knowledge_document_id" in updates
        and updates["knowledge_document_id"] != session["knowledge_document_id"]
    ):
        raise DevMindError("a Learning Session cannot be relinked to another Knowledge document")
    session.update(updates)
    session["last_activity"] = updates.get("last_activity", utc_now())
    _validate_session(session)
    if session["status"] not in SESSION_TRANSITIONS[previous_status]:
        raise DevMindError(
            f"invalid Learning Session transition: {previous_status} → {session['status']}"
        )
    atomic_write_json(_session_path(root, session_id), session)
    if "status" in updates:
        _update_case_status(root, session["learning_case_id"], session["status"])
    return session


def list_sessions(
    vault: str | Path,
    *,
    project_source_id: str | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    root = absolute_path(vault)
    directory = root / "learning/sessions"
    sessions: list[dict[str, Any]] = []
    if not directory.is_dir():
        return sessions
    for path in sorted(directory.glob("ls_*.json")):
        session = get_session(root, path.stem)
        if project_source_id and session["project_source_id"] != project_source_id:
            continue
        if status and session["status"] != status:
            continue
        sessions.append(session)
    return sorted(sessions, key=lambda item: item["last_activity"], reverse=True)


def active_for_cwd(vault: str | Path, cwd: str | Path) -> dict[str, Any] | None:
    root = absolute_path(vault)
    resolved = resolve_project(cwd, root)
    if not resolved.get("registered"):
        return None
    sessions = list_sessions(root, project_source_id=resolved["id"], status="active")
    return sessions[0] if sessions else None


def resume_session(
    vault: str | Path,
    session_id: str,
    *,
    claude_session_id: str | None = None,
    transcript_path: str | None = None,
) -> dict[str, Any]:
    root = absolute_path(vault)
    session = get_session(root, session_id)
    _assert_resume_integrity(root, session)
    conflicts = [
        item
        for item in list_sessions(root, project_source_id=session["project_source_id"], status="active")
        if item["id"] != session_id
    ]
    if conflicts:
        raise DevMindError(f"Project Source already has active Learning Session {conflicts[0]['id']}")
    sessions = list(session["claude_sessions"])
    if claude_session_id:
        sessions.append(
            {
                "session_id": claude_session_id,
                "transcript_path": transcript_path,
                "started_at": utc_now(),
                "ended_at": None,
                "reason": None,
            }
        )
    return update_session(root, session_id, {"status": "active", "claude_sessions": sessions})


def pause_session(
    vault: str | Path,
    session_id: str,
    *,
    claude_session_id: str | None = None,
    transcript_path: str | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    root = absolute_path(vault)
    session = get_session(root, session_id)
    now = utc_now()
    sessions = list(session["claude_sessions"])
    matched = False
    if claude_session_id:
        for claude_session in reversed(sessions):
            if claude_session.get("session_id") == claude_session_id:
                claude_session.update(
                    {
                        "transcript_path": transcript_path or claude_session.get("transcript_path"),
                        "ended_at": now,
                        "reason": reason,
                    }
                )
                matched = True
                break
        if not matched:
            sessions.append(
                {
                    "session_id": claude_session_id,
                    "transcript_path": transcript_path,
                    "started_at": None,
                    "ended_at": now,
                    "reason": reason,
                }
            )
    return update_session(
        root,
        session_id,
        {"status": "paused", "claude_sessions": sessions, "last_activity": now},
    )


def paused_for_cwd(vault: str | Path, cwd: str | Path) -> list[dict[str, Any]]:
    root = absolute_path(vault)
    resolved = resolve_project(cwd, root)
    if not resolved.get("registered"):
        return []
    return list_sessions(root, project_source_id=resolved["id"], status="paused")


def case_name(vault: str | Path, learning_case_id: str) -> str:
    root = absolute_path(vault)
    registry_path = root / ".devmind/case-registry.json"
    try:
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        return registry["items"][learning_case_id].get("name") or learning_case_id
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError):
        return learning_case_id


def _update_case_status(vault: Path, learning_case_id: str, status: str) -> None:
    case_status = "active" if status == "active" else status
    registry_path = vault / ".devmind/case-registry.json"
    try:
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        relative = registry["items"][learning_case_id]["path"]
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError) as exc:
        raise DevMindError(f"Learning Case is not registered: {learning_case_id}") from exc
    path = vault / relative
    update_markdown(path, {"status": case_status, "updated_at": utc_now()})
    upsert_registry(vault, "case", path)


def _session_path(vault: Path, session_id: str) -> Path:
    return vault / f"learning/sessions/{session_id}.json"


def _assert_resume_integrity(vault: Path, session: dict[str, Any]) -> None:
    """Prevent a partial resume write when canonical references are orphaned."""

    registry_path = vault / ".devmind/case-registry.json"
    try:
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        relative = registry["items"][session["learning_case_id"]]["path"]
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError) as exc:
        raise DevMindError(
            f"cannot resume orphaned Learning Session: missing Case {session['learning_case_id']}"
        ) from exc
    if not (vault / relative).is_file():
        raise DevMindError(
            f"cannot resume orphaned Learning Session: canonical Case file is missing for "
            f"{session['learning_case_id']}"
        )
    source_path = vault / f".devmind/projects/{session['project_source_id']}/source.json"
    if not source_path.is_file():
        raise DevMindError(
            f"cannot resume orphaned Learning Session: missing Project Source "
            f"{session['project_source_id']}"
        )


def _validate_reference(data: dict[str, Any], field: str, prefix: str) -> None:
    value = data.get(field)
    if not isinstance(value, str) or not value.startswith(prefix):
        raise DevMindError(f"{field} must start with {prefix!r}")


def _validate_session(data: dict[str, Any]) -> None:
    if data.get("schema") != SESSION_SCHEMA:
        raise DevMindError("unsupported Learning Session schema")
    _validate_reference(data, "id", "ls_")
    _validate_reference(data, "learning_case_id", "lc_")
    _validate_reference(data, "project_source_id", "ps_")
    if data.get("status") not in SESSION_STATUSES:
        raise DevMindError(f"invalid Learning Session status: {data.get('status')!r}")
    if not isinstance(data.get("claude_sessions"), list):
        raise DevMindError("claude_sessions must be a list")
    knowledge_document_id = data.get("knowledge_document_id")
    if knowledge_document_id is not None and (
        not isinstance(knowledge_document_id, str) or not knowledge_document_id.startswith("kn_")
    ):
        raise DevMindError("knowledge_document_id must start with 'kn_'")
    knowledge_document_ids = data.get("knowledge_document_ids")
    if not isinstance(knowledge_document_ids, list) or any(
        not isinstance(item, str) or not item.startswith("kn_")
        for item in knowledge_document_ids
    ):
        raise DevMindError("knowledge_document_ids must be a list of Knowledge ids")
    if len(knowledge_document_ids) != len(set(knowledge_document_ids)):
        raise DevMindError("knowledge_document_ids must not contain duplicates")
    if knowledge_document_id and knowledge_document_id not in knowledge_document_ids:
        raise DevMindError("knowledge_document_ids must include knowledge_document_id")
    for field in ("coverage_ledger", "source_exposure", "misconceptions", "pending_items"):
        if not isinstance(data.get(field), list):
            raise DevMindError(f"{field} must be a list")


def _with_runtime_defaults(data: dict[str, Any]) -> dict[str, Any]:
    """Read v1 sessions written before incremental learning state was added."""

    normalized = {**SESSION_RUNTIME_DEFAULTS, **data}
    if normalized.get("knowledge_document_id") and not normalized.get("knowledge_document_ids"):
        normalized["knowledge_document_ids"] = [normalized["knowledge_document_id"]]
    return normalized
