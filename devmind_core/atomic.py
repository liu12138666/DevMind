"""Crash-resistant atomic filesystem writes."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any


def atomic_write_text(path: str | Path, content: str, *, mode: int | None = None) -> Path:
    """Write text through a sibling temporary file and atomic rename.

    The canonical target is never truncated in place. A failed write leaves the
    previous target intact, while a successful write fsyncs both file and parent
    directory where the platform permits it.
    """

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        dir=target.parent,
        prefix=f".{target.name}.",
        suffix=".tmp",
    )
    temp = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        if mode is not None:
            os.chmod(temp, mode)
        os.replace(temp, target)
        _fsync_directory(target.parent)
        return target
    except BaseException:
        try:
            temp.unlink(missing_ok=True)
        finally:
            raise


def atomic_write_json(path: str | Path, value: Any, *, mode: int | None = None) -> Path:
    """Atomically write stable, human-readable UTF-8 JSON."""

    content = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    return atomic_write_text(path, content, mode=mode)


def _fsync_directory(directory: Path) -> None:
    flags = os.O_RDONLY
    if hasattr(os, "O_DIRECTORY"):
        flags |= os.O_DIRECTORY
    try:
        fd = os.open(directory, flags)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)
