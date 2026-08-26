"""Safe initialization and adoption of user-owned Markdown Vaults."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .atomic import atomic_write_json
from .errors import VaultError
from .layout import REGISTRY_TYPES, VAULT_DIRECTORIES
from .registry import empty_registry, rebuild_all
from .structure import sync_structure
from .util import absolute_path


def initialize_vault(
    path: str | Path,
    *,
    adopt: bool = False,
    forbidden_root: str | Path | None = None,
) -> dict[str, Any]:
    """Create or adopt a Vault without overwriting canonical Markdown."""

    root = absolute_path(path)
    if forbidden_root is not None:
        plugin_root = absolute_path(forbidden_root)
        if root == plugin_root or root.is_relative_to(plugin_root):
            raise VaultError("the DevMind plugin directory cannot contain the knowledge Vault")

    if adopt:
        if not root.is_dir():
            raise VaultError(f"cannot adopt missing directory: {root}")
    elif root.exists():
        if not root.is_dir():
            raise VaultError(f"vault path is not a directory: {root}")
        if any(root.iterdir()):
            raise VaultError(f"directory is not empty; use 'vault adopt' to preserve its contents: {root}")
    else:
        root.mkdir(parents=True)

    for relative in VAULT_DIRECTORIES:
        (root / relative).mkdir(parents=True, exist_ok=True)

    for asset_type, spec in REGISTRY_TYPES.items():
        registry_path = root / spec["registry"]
        if registry_path.exists():
            _validate_existing_registry(registry_path, spec["registry_schema"])
        else:
            atomic_write_json(registry_path, empty_registry(asset_type))

    sync_structure(root)
    registries = rebuild_all(root)
    return {
        "vault_path": str(root),
        "mode": "adopt" if adopt else "init",
        "canonical_counts": {
            asset_type: len(registry["items"]) for asset_type, registry in registries.items()
        },
    }


def _validate_existing_registry(path: Path, expected_schema: str) -> None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise VaultError(f"existing registry is invalid and was not overwritten: {path}: {exc}") from exc
    if value.get("schema") != expected_schema or not isinstance(value.get("items"), dict):
        raise VaultError(f"existing registry has an unsupported schema and was not overwritten: {path}")
