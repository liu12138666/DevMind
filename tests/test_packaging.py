from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.package_plugin import package


class PackagingTests(unittest.TestCase):
    def test_plugin_zip_contains_runtime_and_excludes_caches(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            archive_path = package(Path(temporary))
            self.assertTrue(archive_path.is_file())
            with zipfile.ZipFile(archive_path) as archive:
                names = set(archive.namelist())
            required = {
                ".claude-plugin/marketplace.json",
                ".claude-plugin/plugin.json",
                "hooks/hooks.json",
                "scripts/devmind.py",
                "scripts/install-user.sh",
                "devmind_core/cli.py",
                "docs/12-background-knowledge-writing-analysis.md",
                "references/core-cli.md",
                "references/interaction-style.md",
                "skills/setup/SKILL.md",
            }
            self.assertTrue(required <= names)
            self.assertFalse(any("__pycache__" in name or name.endswith(".pyc") for name in names))

    def test_marketplace_installs_plugin_from_repository_root(self) -> None:
        import json

        root = Path(__file__).resolve().parent.parent
        marketplace = json.loads(
            (root / ".claude-plugin/marketplace.json").read_text(encoding="utf-8")
        )
        manifest = json.loads(
            (root / ".claude-plugin/plugin.json").read_text(encoding="utf-8")
        )
        self.assertEqual("devmind", marketplace["name"])
        self.assertEqual(1, len(marketplace["plugins"]))
        self.assertEqual(manifest["name"], marketplace["plugins"][0]["name"])
        self.assertEqual("./", marketplace["plugins"][0]["source"])


if __name__ == "__main__":
    unittest.main()
