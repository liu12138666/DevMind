"""Global DevMind configuration, kept separate from the user Vault."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .atomic import atomic_write_json
from .errors import ConfigError
from .util import absolute_path


CONFIG_SCHEMA = "devmind.config.v1"
CONFIG_DIR_ENV = "DEVMIND_CONFIG_DIR"


@dataclass(frozen=True, slots=True)
class Config:
    schema_version: str
    vault_path: str
    obsidian: bool

    @property
    def vault(self) -> Path:
        return Path(self.vault_path)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def config_dir() -> Path:
    override = os.environ.get(CONFIG_DIR_ENV)
    return absolute_path(override) if override else Path.home() / ".devmind"


def config_path() -> Path:
    return config_dir() / "config.json"


def get_config(*, required: bool = True) -> Config | None:
    path = config_path()
    if not path.exists():
        if required:
            raise ConfigError(f"DevMind is not configured; expected {path}")
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ConfigError(f"cannot read valid config from {path}: {exc}") from exc
    return validate_config(raw, source=path)


def set_vault(path: str | Path, *, obsidian: bool = False) -> Config:
    vault = absolute_path(path)
    if not vault.is_dir():
        raise ConfigError(f"vault directory does not exist: {vault}")
    if not (vault / "knowledge").is_dir() or not (vault / ".devmind").is_dir():
        raise ConfigError(f"directory is not an initialized/adopted DevMind Vault: {vault}")
    config = Config(CONFIG_SCHEMA, str(vault), bool(obsidian))
    atomic_write_json(config_path(), config.to_dict(), mode=0o600)
    return config


def validate_config(raw: Any, *, source: str | Path = "config") -> Config:
    if not isinstance(raw, dict):
        raise ConfigError(f"{source}: config must be a JSON object")
    expected = {"schema_version", "vault_path", "obsidian"}
    missing = sorted(expected - raw.keys())
    if missing:
        raise ConfigError(f"{source}: missing config fields: {', '.join(missing)}")
    if raw["schema_version"] != CONFIG_SCHEMA:
        raise ConfigError(f"{source}: unsupported schema_version {raw['schema_version']!r}")
    if not isinstance(raw["vault_path"], str) or not Path(raw["vault_path"]).is_absolute():
        raise ConfigError(f"{source}: vault_path must be an absolute path")
    if not isinstance(raw["obsidian"], bool):
        raise ConfigError(f"{source}: obsidian must be true or false")
    return Config(CONFIG_SCHEMA, str(absolute_path(raw["vault_path"])), raw["obsidian"])
