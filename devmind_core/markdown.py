"""Canonical Markdown serialization that preserves readable YAML frontmatter."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .atomic import atomic_write_text
from .errors import FrontmatterError
from .frontmatter import parse_frontmatter


def read_markdown(path: str | Path) -> tuple[dict[str, Any], str]:
    file_path = Path(path)
    try:
        text = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise FrontmatterError(f"cannot read Markdown file {file_path}: {exc}") from exc
    metadata = parse_frontmatter(text, source=str(file_path))
    lines = text.splitlines(keepends=True)
    try:
        end = next(index for index in range(1, len(lines)) if lines[index].strip() == "---")
    except StopIteration as exc:
        raise FrontmatterError(f"{file_path}: unterminated YAML frontmatter") from exc
    return metadata, "".join(lines[end + 1 :]).lstrip("\n")


def render_markdown(metadata: dict[str, Any], body: str) -> str:
    frontmatter = "\n".join(_yaml_mapping(metadata, 0))
    normalized_body = body.rstrip() + "\n" if body.strip() else ""
    return f"---\n{frontmatter}\n---\n\n{normalized_body}"


def write_markdown(path: str | Path, metadata: dict[str, Any], body: str) -> Path:
    return atomic_write_text(path, render_markdown(metadata, body))


def update_markdown(path: str | Path, updates: dict[str, Any]) -> tuple[dict[str, Any], Path]:
    metadata, body = read_markdown(path)
    metadata.update(updates)
    return metadata, write_markdown(path, metadata, body)


def _yaml_mapping(value: dict[str, Any], indent: int) -> list[str]:
    lines: list[str] = []
    prefix = " " * indent
    for key, item in value.items():
        if isinstance(item, dict):
            if item:
                lines.append(f"{prefix}{key}:")
                lines.extend(_yaml_mapping(item, indent + 2))
            else:
                lines.append(f"{prefix}{key}: {{}}")
        elif isinstance(item, list):
            if not item:
                lines.append(f"{prefix}{key}: []")
            else:
                lines.append(f"{prefix}{key}:")
                lines.extend(_yaml_list(item, indent + 2))
        else:
            lines.append(f"{prefix}{key}: {_yaml_scalar(item)}")
    return lines


def _yaml_list(value: list[Any], indent: int) -> list[str]:
    lines: list[str] = []
    prefix = " " * indent
    for item in value:
        if isinstance(item, dict):
            if not item:
                lines.append(f"{prefix}- {{}}")
                continue
            first = True
            for key, child in item.items():
                marker = "- " if first else "  "
                if isinstance(child, (dict, list)):
                    lines.append(f"{prefix}{marker}{key}:")
                    nested_indent = indent + 4
                    lines.extend(
                        _yaml_mapping(child, nested_indent)
                        if isinstance(child, dict)
                        else _yaml_list(child, nested_indent)
                    )
                else:
                    lines.append(f"{prefix}{marker}{key}: {_yaml_scalar(child)}")
                first = False
        elif isinstance(item, list):
            lines.append(f"{prefix}-")
            lines.extend(_yaml_list(item, indent + 2))
        else:
            lines.append(f"{prefix}- {_yaml_scalar(item)}")
    return lines


def _yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(str(value), ensure_ascii=False)
