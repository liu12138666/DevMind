"""Rebuildable indexes derived from canonical Markdown assets."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .atomic import atomic_write_json
from .errors import RegistryError
from .frontmatter import FrontmatterError, read_frontmatter
from .layout import REGISTRY_TYPES
from .util import absolute_path, relative_posix, utc_now


def empty_registry(asset_type: str) -> dict[str, Any]:
    spec = _spec(asset_type)
    return {
        "schema": spec["registry_schema"],
        "updated_at": utc_now(),
        "items": {},
    }


def rebuild_registry(vault: str | Path, asset_type: str) -> dict[str, Any]:
    root = absolute_path(vault)
    registry = build_registry(root, asset_type)
    atomic_write_json(root / _spec(asset_type)["registry"], registry)
    return registry


def rebuild_all(vault: str | Path) -> dict[str, dict[str, Any]]:
    root = absolute_path(vault)
    built = {asset_type: build_registry(root, asset_type) for asset_type in REGISTRY_TYPES}
    for asset_type, registry in built.items():
        atomic_write_json(root / _spec(asset_type)["registry"], registry)
    return built


def build_registry(vault: str | Path, asset_type: str) -> dict[str, Any]:
    root = absolute_path(vault)
    spec = _spec(asset_type)
    canonical_root = root / spec["directory"]
    if not canonical_root.is_dir():
        raise RegistryError(f"canonical directory does not exist: {canonical_root}")
    items: dict[str, dict[str, Any]] = {}
    paths: dict[str, str] = {}
    for path in sorted(canonical_root.rglob("*.md")):
        if path.is_symlink() or not path.is_file():
            continue
        metadata = _read_candidate(path, root, asset_type)
        if metadata is None:
            continue
        asset_id = metadata["id"]
        relative = relative_posix(path, root)
        if asset_id in items:
            raise RegistryError(
                f"duplicate {asset_type} ID {asset_id!r}: {items[asset_id]['path']} and {relative}"
            )
        if relative in paths:
            raise RegistryError(f"duplicate canonical path {relative!r}")
        items[asset_id] = _registry_entry(asset_type, relative, metadata)
        paths[relative] = asset_id
    return {
        "schema": spec["registry_schema"],
        "updated_at": utc_now(),
        "items": dict(sorted(items.items())),
    }


def upsert_registry(vault: str | Path, asset_type: str, file_path: str | Path) -> dict[str, Any]:
    root = absolute_path(vault)
    spec = _spec(asset_type)
    path = absolute_path(file_path)
    try:
        path.relative_to((root / spec["directory"]).resolve(strict=False))
    except ValueError as exc:
        raise RegistryError(f"{asset_type} file must be inside {root / spec['directory']}: {path}") from exc
    metadata = _validate_asset(path, root, asset_type)
    registry_path = root / spec["registry"]
    registry = _load_registry(registry_path, asset_type)
    relative = relative_posix(path, root)
    for existing_id, entry in registry["items"].items():
        if entry.get("path") == relative and existing_id != metadata["id"]:
            raise RegistryError(f"path {relative!r} is already registered as {existing_id}")
    registry["items"][metadata["id"]] = _registry_entry(asset_type, relative, metadata)
    registry["items"] = dict(sorted(registry["items"].items()))
    registry["updated_at"] = utc_now()
    atomic_write_json(registry_path, registry)
    return registry


def _validate_asset(path: Path, vault: Path, asset_type: str) -> dict[str, Any]:
    spec = _spec(asset_type)
    if not path.is_file():
        raise RegistryError(f"canonical Markdown file does not exist: {path}")
    try:
        metadata = read_frontmatter(path)
    except FrontmatterError as exc:
        raise RegistryError(str(exc)) from exc
    if metadata.get("schema") != spec["schema"]:
        raise RegistryError(
            f"{relative_posix(path, vault)}: expected schema {spec['schema']!r}, "
            f"got {metadata.get('schema')!r}"
        )
    asset_id = metadata.get("id")
    if not isinstance(asset_id, str) or not asset_id.startswith(spec["prefix"]):
        raise RegistryError(
            f"{relative_posix(path, vault)}: id must start with {spec['prefix']!r}"
        )
    return metadata


def _read_candidate(path: Path, vault: Path, asset_type: str) -> dict[str, Any] | None:
    """Return DevMind metadata while ignoring unrelated adopted Markdown."""

    spec = _spec(asset_type)
    try:
        metadata = read_frontmatter(path)
    except FrontmatterError as exc:
        try:
            preview = path.read_text(encoding="utf-8")[:4096]
        except (OSError, UnicodeError):
            preview = ""
        if "schema: devmind." in preview:
            raise RegistryError(str(exc)) from exc
        return None
    schema = metadata.get("schema")
    if schema != spec["schema"]:
        if isinstance(schema, str) and schema.startswith("devmind."):
            raise RegistryError(
                f"{relative_posix(path, vault)}: DevMind asset with schema {schema!r} "
                f"is stored in the {asset_type} directory"
            )
        return None
    return _validate_asset(path, vault, asset_type)


def _registry_entry(asset_type: str, relative: str, metadata: dict[str, Any]) -> dict[str, Any]:
    entry: dict[str, Any] = {"path": relative}
    if isinstance(metadata.get("name"), str):
        entry["name"] = metadata["name"]
    if asset_type == "knowledge":
        entry["aliases"] = metadata.get("aliases") or []
        entry["category"] = metadata.get("category")
        entry["state"] = metadata.get("state")
        entry["confidence"] = metadata.get("confidence")
        entry["document_kind"] = metadata.get("document_kind", "concept")
    elif asset_type == "case":
        entry["project_source_id"] = metadata.get("project_source_id")
        entry["status"] = metadata.get("status")
    else:
        entry["knowledge_id"] = metadata.get("knowledge_id")
        entry["learning_case_id"] = metadata.get("learning_case_id")
        entry["project_source_id"] = metadata.get("project_source_id")
        entry["signal"] = metadata.get("signal")
    return entry


def _load_registry(path: Path, asset_type: str) -> dict[str, Any]:
    if not path.exists():
        return empty_registry(asset_type)
    try:
        registry = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RegistryError(f"cannot read registry {path}: {exc}; run registry rebuild") from exc
    spec = _spec(asset_type)
    if registry.get("schema") != spec["registry_schema"] or not isinstance(
        registry.get("items"), dict
    ):
        raise RegistryError(f"invalid registry {path}; run registry rebuild")
    return registry


def _spec(asset_type: str) -> dict[str, str]:
    normalized = asset_type.lower().removesuffix("s")
    if normalized == "learning-case":
        normalized = "case"
    try:
        return REGISTRY_TYPES[normalized]
    except KeyError as exc:
        allowed = ", ".join(REGISTRY_TYPES)
        raise RegistryError(f"unknown registry type {asset_type!r}; expected: {allowed}") from exc
