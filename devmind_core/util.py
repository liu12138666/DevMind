"""Small shared helpers with deterministic output."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path


def utc_now() -> str:
    """Return an ISO-8601 UTC timestamp with second precision."""

    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def absolute_path(value: str | Path) -> Path:
    """Expand a user path and return a normalized absolute path."""

    return Path(value).expanduser().resolve(strict=False)


def relative_posix(path: Path, root: Path) -> str:
    """Return a safe POSIX path relative to root or raise ValueError."""

    return path.resolve(strict=False).relative_to(root.resolve(strict=False)).as_posix()
