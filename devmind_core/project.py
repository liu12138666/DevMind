"""Stable local project identity and rebuildable Project Source storage."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from .atomic import atomic_write_json
from .errors import DevMindError
from .ids import new_id
from .util import absolute_path, utc_now


PROJECT_REGISTRY_SCHEMA = "devmind.project-registry.v1"
PROJECT_SOURCE_SCHEMA = "devmind.project-source.v1"


def resolve_project(cwd: str | Path, vault: str | Path | None = None) -> dict[str, Any]:
    current = absolute_path(cwd)
    if not current.is_dir():
        raise DevMindError(f"project working directory does not exist: {current}")
    git_root = _git(current, "rev-parse", "--show-toplevel", required=False)
    now = utc_now()
    if git_root:
        root = absolute_path(git_root)
        remote = canonical_remote(_git(root, "remote", "get-url", "origin", required=False))
        commit = _git(root, "rev-parse", "HEAD", required=False)
        result: dict[str, Any] = {
            "schema": PROJECT_SOURCE_SCHEMA,
            "type": "git",
            "path": str(root),
            "display_name": root.name,
            "remote": remote,
            "fingerprint": remote or f"git-path:{_path_fingerprint(root)}",
            "current_commit": commit,
            "first_seen": now,
            "last_seen": now,
            "last_analyzed_commit": None,
        }
    else:
        result = {
            "schema": PROJECT_SOURCE_SCHEMA,
            "type": "directory",
            "path": str(current),
            "display_name": current.name,
            "remote": None,
            "fingerprint": f"path:{_path_fingerprint(current)}",
            "current_commit": None,
            "first_seen": now,
            "last_seen": now,
            "last_analyzed_commit": None,
        }
    if vault is not None:
        match = find_project(vault, fingerprint=result["fingerprint"], path=result["path"])
        if match:
            result["id"] = match["id"]
            result["registered"] = True
            result["first_seen"] = match.get("first_seen", result["first_seen"])
            result["last_analyzed_commit"] = match.get("last_analyzed_commit")
        else:
            result["registered"] = False
    return result


def register_project(vault: str | Path, source: dict[str, Any]) -> dict[str, Any]:
    root = absolute_path(vault)
    _validate_source_input(source)
    registry = _load_registry(root)
    match = _find_in_registry(registry, source.get("fingerprint"), source["path"])
    now = utc_now()
    if match:
        project_id = match
        existing = _load_source(root, project_id)
        registered = {
            **existing,
            **source,
            "schema": PROJECT_SOURCE_SCHEMA,
            "id": project_id,
            "first_seen": existing.get("first_seen", source.get("first_seen", now)),
            "last_seen": now,
            "last_analyzed_commit": source.get("last_analyzed_commit")
            or existing.get("last_analyzed_commit"),
        }
    else:
        project_id = source.get("id") or new_id("ps")
        if not isinstance(project_id, str) or not project_id.startswith("ps_"):
            raise DevMindError("Project Source id must start with 'ps_'")
        if project_id in registry["items"]:
            raise DevMindError(
                f"Project Source id {project_id} already belongs to a different project identity"
            )
        registered = {
            **source,
            "schema": PROJECT_SOURCE_SCHEMA,
            "id": project_id,
            "first_seen": source.get("first_seen", now),
            "last_seen": now,
            "last_analyzed_commit": source.get("last_analyzed_commit"),
        }
    source_path = _source_path(root, project_id)
    atomic_write_json(source_path, registered)
    registry["items"][project_id] = {
        "path": registered["path"],
        "remote": registered.get("remote"),
        "fingerprint": registered["fingerprint"],
        "source_file": source_path.relative_to(root).as_posix(),
        "last_seen": registered["last_seen"],
    }
    registry["items"] = dict(sorted(registry["items"].items()))
    registry["updated_at"] = now
    atomic_write_json(_registry_path(root), registry)
    return registered


def resolve_and_register(cwd: str | Path, vault: str | Path) -> dict[str, Any]:
    return register_project(vault, resolve_project(cwd, vault))


def find_project(
    vault: str | Path, *, fingerprint: str | None = None, path: str | None = None
) -> dict[str, Any] | None:
    root = absolute_path(vault)
    registry = _load_registry(root)
    project_id = _find_in_registry(registry, fingerprint, path)
    return _load_source(root, project_id) if project_id else None


def get_project(vault: str | Path, project_id: str) -> dict[str, Any]:
    return _load_source(absolute_path(vault), project_id)


def list_projects(vault: str | Path) -> list[dict[str, Any]]:
    root = absolute_path(vault)
    return [_load_source(root, project_id) for project_id in _load_registry(root)["items"]]


def rebuild_project_registry(vault: str | Path) -> dict[str, Any]:
    root = absolute_path(vault)
    projects_root = root / ".devmind/projects"
    registry = {"schema": PROJECT_REGISTRY_SCHEMA, "updated_at": utc_now(), "items": {}}
    fingerprints: dict[str, str] = {}
    for source_path in sorted(projects_root.glob("ps_*/source.json")):
        project_id = source_path.parent.name
        source = _load_source(root, project_id)
        fingerprint = source["fingerprint"]
        if fingerprint in fingerprints:
            raise DevMindError(
                f"duplicate Project Source fingerprint {fingerprint!r}: "
                f"{fingerprints[fingerprint]} and {project_id}"
            )
        fingerprints[fingerprint] = project_id
        registry["items"][project_id] = {
            "path": source["path"],
            "remote": source.get("remote"),
            "fingerprint": fingerprint,
            "source_file": source_path.relative_to(root).as_posix(),
            "last_seen": source.get("last_seen"),
        }
    atomic_write_json(_registry_path(root), registry)
    return registry


def update_project(vault: str | Path, project_id: str, updates: dict[str, Any]) -> dict[str, Any]:
    root = absolute_path(vault)
    source = _load_source(root, project_id)
    source.update(updates)
    return register_project(root, source)


def canonical_remote(value: str | None) -> str | None:
    if not value:
        return None
    remote = value.strip()
    scp = re.fullmatch(r"(?:[^@/]+@)?([^:/]+):(.+)", remote)
    if scp and "://" not in remote:
        host, path = scp.groups()
        remote = f"https://{host}/{path}"
    parts = urlsplit(remote)
    if parts.scheme in {"http", "https", "ssh", "git"} and parts.hostname:
        path = parts.path.rstrip("/")
        if path.endswith(".git"):
            path = path[:-4]
        scheme = "https" if parts.scheme in {"ssh", "git"} else parts.scheme
        return urlunsplit((scheme, parts.hostname.lower(), path, "", ""))
    return remote.removesuffix(".git").rstrip("/")


def _git(cwd: Path, *arguments: str, required: bool) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(cwd), *arguments],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        if required:
            raise DevMindError(f"cannot execute git: {exc}") from exc
        return None
    if result.returncode != 0:
        if required:
            raise DevMindError(f"git {' '.join(arguments)} failed")
        return None
    return result.stdout.strip() or None


def _path_fingerprint(path: Path) -> str:
    return hashlib.sha256(str(path.resolve()).encode("utf-8")).hexdigest()


def _registry_path(vault: Path) -> Path:
    return vault / ".devmind/projects/registry.json"


def _source_path(vault: Path, project_id: str) -> Path:
    return vault / f".devmind/projects/{project_id}/source.json"


def _load_registry(vault: Path) -> dict[str, Any]:
    path = _registry_path(vault)
    if not path.exists():
        return {"schema": PROJECT_REGISTRY_SCHEMA, "updated_at": utc_now(), "items": {}}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DevMindError(f"cannot read Project Source registry {path}: {exc}") from exc
    if value.get("schema") != PROJECT_REGISTRY_SCHEMA or not isinstance(value.get("items"), dict):
        raise DevMindError(f"invalid Project Source registry: {path}")
    return value


def _load_source(vault: Path, project_id: str) -> dict[str, Any]:
    path = _source_path(vault, project_id)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise DevMindError(f"unknown Project Source: {project_id}") from exc
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DevMindError(f"cannot read Project Source {path}: {exc}") from exc
    if value.get("schema") != PROJECT_SOURCE_SCHEMA or value.get("id") != project_id:
        raise DevMindError(f"invalid Project Source file: {path}")
    return value


def _find_in_registry(
    registry: dict[str, Any], fingerprint: str | None, path: str | None
) -> str | None:
    if fingerprint:
        for project_id, item in registry["items"].items():
            if item.get("fingerprint") == fingerprint:
                return project_id
    if path:
        normalized = str(absolute_path(path))
        for project_id, item in registry["items"].items():
            if item.get("path") == normalized:
                return project_id
    return None


def _validate_source_input(source: dict[str, Any]) -> None:
    if not isinstance(source, dict):
        raise DevMindError("Project Source input must be a JSON object")
    if source.get("type") not in {"git", "directory"}:
        raise DevMindError("Project Source type must be 'git' or 'directory'")
    path = source.get("path")
    if not isinstance(path, str) or not Path(path).is_absolute():
        raise DevMindError("Project Source path must be absolute")
    if not isinstance(source.get("fingerprint"), str):
        raise DevMindError("Project Source fingerprint is required")
    for field in ("display_name", "knowledge_subject"):
        value = source.get(field)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise DevMindError(f"Project Source {field} must be a non-empty string")
