"""Synchronize the human-readable knowledge directory index."""

from __future__ import annotations

from pathlib import Path

from .atomic import atomic_write_text
from .errors import VaultError
from .util import absolute_path


STRUCTURE_PATH = ".devmind/knowledge-structure.md"


def sync_structure(vault: str | Path) -> Path:
    root = absolute_path(vault)
    knowledge = root / "knowledge"
    if not knowledge.is_dir():
        raise VaultError(f"knowledge directory does not exist: {knowledge}")
    tree = _render_tree(knowledge)
    content = (
        "# 知识库结构\n\n"
        "此文件映射当前知识目录树，用于内容路由，不是固定不变的分类约束。\n\n"
        "```text\n"
        f"{tree}"
        "```\n"
    )
    target = root / STRUCTURE_PATH
    atomic_write_text(target, content)
    return target


def _render_tree(knowledge: Path) -> str:
    lines = ["knowledge/"]

    def visit(directory: Path, prefix: str) -> None:
        children = sorted(
            (
                child
                for child in directory.iterdir()
                if child.is_dir() and not child.name.startswith(".") and not child.is_symlink()
            ),
            key=lambda path: path.name.casefold(),
        )
        for index, child in enumerate(children):
            last = index == len(children) - 1
            connector = "└── " if last else "├── "
            lines.append(f"{prefix}{connector}{child.name}/")
            visit(child, prefix + ("    " if last else "│   "))

    visit(knowledge, "")
    return "\n".join(lines) + "\n"
