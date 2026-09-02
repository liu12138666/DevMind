#!/usr/bin/env python3
"""Build a deterministic local DevMind plugin zip."""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
INCLUDE_FILES = ("README.md", "CHANGELOG.md")
INCLUDE_DIRECTORIES = (
    ".claude-plugin",
    "skills",
    "hooks",
    "scripts",
    "devmind_core",
    "references",
    "schemas",
    "docs",
)
EXCLUDED_NAMES = {".DS_Store", "__pycache__"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}


def package(output_directory: Path) -> Path:
    manifest = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    output_directory.mkdir(parents=True, exist_ok=True)
    target = output_directory / f"devmind-{manifest['version']}.zip"
    files = [ROOT / name for name in INCLUDE_FILES if (ROOT / name).is_file()]
    for directory in INCLUDE_DIRECTORIES:
        files.extend(path for path in (ROOT / directory).rglob("*") if path.is_file())
    files = sorted(
        (
            path
            for path in files
            if not EXCLUDED_NAMES.intersection(path.parts)
            and path.suffix not in EXCLUDED_SUFFIXES
        ),
        key=lambda path: path.relative_to(ROOT).as_posix(),
    )
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            relative = path.relative_to(ROOT).as_posix()
            info = zipfile.ZipInfo(relative, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if path.stat().st_mode & 0o111 else 0o644) << 16
            archive.writestr(info, path.read_bytes())
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    print(package(args.output_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
