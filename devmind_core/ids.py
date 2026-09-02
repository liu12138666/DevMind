"""Stable ID generation for every DevMind entity type."""

from __future__ import annotations

import uuid

from .errors import DevMindError


PREFIXES = {
    "kn": "kn_",
    "ev": "ev_",
    "lc": "lc_",
    "ls": "ls_",
    "ps": "ps_",
    "tb": "tb_",
}


def new_id(kind: str) -> str:
    """Return a sortable UUIDv7-backed ID with the requested stable prefix."""

    normalized = kind.removesuffix("_").lower()
    try:
        prefix = PREFIXES[normalized]
    except KeyError as exc:
        allowed = ", ".join(PREFIXES)
        raise DevMindError(f"unknown ID type {kind!r}; expected one of: {allowed}") from exc

    generator = getattr(uuid, "uuid7", uuid.uuid4)
    return f"{prefix}{generator().hex}"
