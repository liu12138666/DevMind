"""Dependency-free reader for DevMind's constrained YAML frontmatter."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .errors import FrontmatterError


_INTEGER = re.compile(r"^-?\d+$")
_FLOAT = re.compile(r"^-?(?:\d+\.\d*|\d*\.\d+)$")


def read_frontmatter(path: str | Path) -> dict[str, Any]:
    file_path = Path(path)
    try:
        text = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise FrontmatterError(f"cannot read Markdown file {file_path}: {exc}") from exc
    return parse_frontmatter(text, source=str(file_path))


def parse_frontmatter(text: str, *, source: str = "<text>") -> dict[str, Any]:
    """Parse the YAML subset used by canonical DevMind Markdown.

    Supported values include nested mappings, block/inline lists, quoted and
    plain scalars, booleans, null, and numbers. This intentionally rejects tabs,
    anchors, tags, and other complex YAML features rather than guessing.
    """

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise FrontmatterError(f"{source}: Markdown must start with YAML frontmatter")
    try:
        end = next(index for index in range(1, len(lines)) if lines[index].strip() == "---")
    except StopIteration as exc:
        raise FrontmatterError(f"{source}: unterminated YAML frontmatter") from exc

    logical = _logical_lines(lines[1:end], source)
    if not logical:
        return {}
    value, index = _parse_mapping(logical, 0, logical[0][0], source)
    if index != len(logical):
        line_no = logical[index][2]
        raise FrontmatterError(f"{source}:{line_no}: unexpected YAML content")
    return value


def _logical_lines(lines: list[str], source: str) -> list[tuple[int, str, int]]:
    result: list[tuple[int, str, int]] = []
    for line_no, raw in enumerate(lines, start=2):
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise FrontmatterError(f"{source}:{line_no}: tabs are not allowed for indentation")
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        result.append((indent, raw[indent:], line_no))
    return result


def _parse_mapping(
    lines: list[tuple[int, str, int]], index: int, indent: int, source: str
) -> tuple[dict[str, Any], int]:
    result: dict[str, Any] = {}
    while index < len(lines):
        current_indent, content, line_no = lines[index]
        if current_indent < indent:
            break
        if current_indent > indent:
            raise FrontmatterError(f"{source}:{line_no}: unexpected indentation")
        if content.startswith("- "):
            break
        if ":" not in content:
            raise FrontmatterError(f"{source}:{line_no}: expected 'key: value'")
        key, raw_value = content.split(":", 1)
        key = key.strip()
        if not key:
            raise FrontmatterError(f"{source}:{line_no}: empty mapping key")
        if key in result:
            raise FrontmatterError(f"{source}:{line_no}: duplicate key {key!r}")
        raw_value = raw_value.strip()
        index += 1
        if raw_value:
            result[key] = _parse_scalar(raw_value, source, line_no)
            continue
        if index >= len(lines) or lines[index][0] <= current_indent:
            result[key] = None
            continue
        child_indent, child_content, _ = lines[index]
        if child_content.startswith("- "):
            result[key], index = _parse_list(lines, index, child_indent, source)
        else:
            result[key], index = _parse_mapping(lines, index, child_indent, source)
    return result, index


def _parse_list(
    lines: list[tuple[int, str, int]], index: int, indent: int, source: str
) -> tuple[list[Any], int]:
    result: list[Any] = []
    while index < len(lines):
        current_indent, content, line_no = lines[index]
        if current_indent < indent:
            break
        if current_indent != indent or not content.startswith("- "):
            if current_indent > indent:
                raise FrontmatterError(f"{source}:{line_no}: unsupported list indentation")
            break
        raw_value = content[2:].strip()
        index += 1
        if not raw_value:
            if index >= len(lines) or lines[index][0] <= current_indent:
                result.append(None)
                continue
            child_indent, child_content, _ = lines[index]
            if child_content.startswith("- "):
                child, index = _parse_list(lines, index, child_indent, source)
            else:
                child, index = _parse_mapping(lines, index, child_indent, source)
            result.append(child)
            continue
        if ":" in raw_value and not _is_quoted(raw_value):
            key, value = raw_value.split(":", 1)
            key = key.strip()
            value = value.strip()
            item: dict[str, Any] = {}
            if value:
                item[key] = _parse_scalar(value, source, line_no)
            elif index >= len(lines) or lines[index][0] <= current_indent:
                item[key] = None
            else:
                child_indent, child_content, _ = lines[index]
                if child_content.startswith("- "):
                    item[key], index = _parse_list(
                        lines, index, child_indent, source
                    )
                else:
                    item[key], index = _parse_mapping(
                        lines, index, child_indent, source
                    )
            if index < len(lines) and lines[index][0] > current_indent:
                continuation, index = _parse_mapping(
                    lines, index, lines[index][0], source
                )
                duplicate = set(item).intersection(continuation)
                if duplicate:
                    raise FrontmatterError(
                        f"{source}:{line_no}: duplicate key {sorted(duplicate)[0]!r}"
                    )
                item.update(continuation)
            result.append(item)
        else:
            result.append(_parse_scalar(raw_value, source, line_no))
    return result, index


def _parse_scalar(value: str, source: str, line_no: int) -> Any:
    if value.startswith("["):
        if not value.endswith("]"):
            raise FrontmatterError(f"{source}:{line_no}: unterminated inline list")
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part.strip(), source, line_no) for part in _split_inline(inner)]
    if value.startswith("{"):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError as exc:
            raise FrontmatterError(f"{source}:{line_no}: inline mappings must be valid JSON") from exc
        return parsed
    if _is_quoted(value):
        if value[0] == '"':
            try:
                return json.loads(value)
            except json.JSONDecodeError as exc:
                raise FrontmatterError(f"{source}:{line_no}: invalid quoted string") from exc
        return value[1:-1].replace("''", "'")
    lowered = value.lower()
    if lowered in {"null", "~"}:
        return None
    if lowered in {"true", "false"}:
        return lowered == "true"
    if _INTEGER.fullmatch(value):
        return int(value)
    if _FLOAT.fullmatch(value):
        return float(value)
    return value


def _split_inline(value: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    quote: str | None = None
    depth = 0
    for char in value:
        if quote:
            current.append(char)
            if char == quote:
                quote = None
            continue
        if char in {'"', "'"}:
            quote = char
            current.append(char)
        elif char in "[{":
            depth += 1
            current.append(char)
        elif char in "]}":
            depth -= 1
            current.append(char)
        elif char == "," and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    parts.append("".join(current))
    return parts


def _is_quoted(value: str) -> bool:
    return len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}
