from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from devmind_core.atomic import atomic_write_text
from devmind_core.config import CONFIG_DIR_ENV, get_config, set_vault
from devmind_core.errors import RegistryError, VaultError
from devmind_core.frontmatter import parse_frontmatter
from devmind_core.ids import PREFIXES, new_id
from devmind_core.markdown import render_markdown
from devmind_core.registry import rebuild_registry
from devmind_core.structure import sync_structure
from devmind_core.vault import initialize_vault


class TemporaryWorkspace(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.config_dir = self.root / "config"
        self.environment = mock.patch.dict(os.environ, {CONFIG_DIR_ENV: str(self.config_dir)})
        self.environment.start()

    def tearDown(self) -> None:
        self.environment.stop()
        self.temporary.cleanup()


class IdTests(unittest.TestCase):
    def test_ids_are_prefixed_and_unique(self) -> None:
        for kind, prefix in PREFIXES.items():
            values = {new_id(kind) for _ in range(200)}
            self.assertEqual(200, len(values))
            self.assertTrue(all(value.startswith(prefix) for value in values))


class AtomicWriteTests(TemporaryWorkspace):
    def test_atomic_write_replaces_complete_content(self) -> None:
        target = self.root / "note.md"
        target.write_text("old", encoding="utf-8")
        atomic_write_text(target, "new\ncontent\n")
        self.assertEqual("new\ncontent\n", target.read_text(encoding="utf-8"))
        self.assertEqual([], list(self.root.glob(".note.md.*.tmp")))

    def test_failed_replace_preserves_canonical_target(self) -> None:
        target = self.root / "note.md"
        target.write_text("canonical", encoding="utf-8")
        with mock.patch("devmind_core.atomic.os.replace", side_effect=OSError("injected")):
            with self.assertRaises(OSError):
                atomic_write_text(target, "partial")
        self.assertEqual("canonical", target.read_text(encoding="utf-8"))
        self.assertEqual([], list(self.root.glob(".note.md.*.tmp")))


class ConfigTests(TemporaryWorkspace):
    def test_config_roundtrip_uses_absolute_vault_path(self) -> None:
        vault = self.root / "vault"
        initialize_vault(vault)
        written = set_vault(vault, obsidian=True)
        loaded = get_config()
        self.assertEqual(written, loaded)
        self.assertEqual("devmind.config.v1", loaded.schema_version)
        self.assertEqual(str(vault.resolve()), loaded.vault_path)
        self.assertTrue(loaded.obsidian)
        self.assertEqual(0o600, self.config_dir.joinpath("config.json").stat().st_mode & 0o777)


class FrontmatterTests(unittest.TestCase):
    def test_schema_examples_nested_fields_parse_without_dependencies(self) -> None:
        value = parse_frontmatter(
            """---
schema: devmind.learning-case.v1
id: lc_demo
name: "Create Order"
scope:
  original:
    - create-order-flow
  expanded: []
feature_evidence:
  - src/page.tsx
  - src/api.ts
---
# Create Order
"""
        )
        self.assertEqual("lc_demo", value["id"])
        self.assertEqual({"original": ["create-order-flow"], "expanded": []}, value["scope"])

    def test_nested_mapping_lists_roundtrip_for_concept_progress(self) -> None:
        metadata = {
            "schema": "devmind.knowledge.v1",
            "concept_progress": [
                {
                    "learning_session_id": "ls_demo",
                    "heading_path": ["流水线创建", "配置解析"],
                    "assessment": {
                        "result": "correct",
                        "claim_checks": [
                            {
                                "claim": "配置先解析",
                                "source_refs": [
                                    {"relative_path": "lib/parser.rb", "symbol": "Parser"}
                                ],
                            }
                        ],
                    },
                }
            ],
        }
        parsed = parse_frontmatter(render_markdown(metadata, "# 测试\n"))
        self.assertEqual(metadata, parsed)


class VaultTests(TemporaryWorkspace):
    def test_init_creates_complete_layout_and_empty_registries(self) -> None:
        vault = self.root / "vault"
        result = initialize_vault(vault)
        self.assertEqual({"knowledge": 0, "case": 0, "evidence": 0}, result["canonical_counts"])
        for relative in (
            "knowledge/fundamentals",
            "knowledge/frontend",
            "knowledge/backend",
            "knowledge/ai",
            "knowledge/engineering",
            "cases",
            "evidence",
            "learning/sessions",
            ".devmind/projects",
            ".devmind/state",
        ):
            self.assertTrue((vault / relative).is_dir(), relative)
        for name in ("knowledge", "case", "evidence"):
            registry = json.loads((vault / f".devmind/{name}-registry.json").read_text())
            self.assertEqual({}, registry["items"])

    def test_init_refuses_nonempty_directory_but_adopt_preserves_notes(self) -> None:
        vault = self.root / "existing"
        vault.mkdir()
        note = vault / "personal.md"
        note.write_text("# Existing note\n", encoding="utf-8")
        with self.assertRaises(VaultError):
            initialize_vault(vault)
        initialize_vault(vault, adopt=True)
        self.assertEqual("# Existing note\n", note.read_text(encoding="utf-8"))

    def test_plugin_directory_cannot_contain_vault(self) -> None:
        plugin = self.root / "plugin"
        plugin.mkdir()
        with self.assertRaises(VaultError):
            initialize_vault(plugin / "vault", forbidden_root=plugin)

    def test_manual_directory_is_reflected_by_structure_sync(self) -> None:
        vault = self.root / "vault"
        initialize_vault(vault)
        (vault / "knowledge/security/oauth").mkdir(parents=True)
        target = sync_structure(vault)
        content = target.read_text(encoding="utf-8")
        self.assertIn("security/", content)
        self.assertIn("oauth/", content)


class RegistryTests(TemporaryWorkspace):
    def setUp(self) -> None:
        super().setUp()
        self.vault = self.root / "vault"
        initialize_vault(self.vault)

    def _knowledge(self, path: str, asset_id: str, name: str) -> Path:
        target = self.vault / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            f"""---
schema: devmind.knowledge.v1
id: {asset_id}
name: {name}
aliases: []
category: backend/database
state: exposed
confidence: low
last_verified: 2026-08-21T00:00:00Z
relations:
  prerequisites: []
  related: []
learned_from: []
---
# {name}
""",
            encoding="utf-8",
        )
        return target

    def test_registry_rebuild_tracks_moved_file_by_stable_id(self) -> None:
        original = self._knowledge("knowledge/backend/transaction.md", "kn_transaction", "Transaction")
        first = rebuild_registry(self.vault, "knowledge")
        self.assertEqual("knowledge/backend/transaction.md", first["items"]["kn_transaction"]["path"])
        moved = self.vault / "knowledge/backend/database/transaction.md"
        moved.parent.mkdir(parents=True)
        original.rename(moved)
        second = rebuild_registry(self.vault, "knowledge")
        self.assertEqual("knowledge/backend/database/transaction.md", second["items"]["kn_transaction"]["path"])

    def test_registry_rebuild_ignores_unrelated_adopted_markdown(self) -> None:
        (self.vault / "knowledge/backend/personal.md").write_text("# Personal note\n")
        registry = rebuild_registry(self.vault, "knowledge")
        self.assertEqual({}, registry["items"])

    def test_registry_rebuild_rejects_duplicate_ids_without_overwriting_old_index(self) -> None:
        self._knowledge("knowledge/backend/one.md", "kn_duplicate", "One")
        previous = rebuild_registry(self.vault, "knowledge")
        self._knowledge("knowledge/frontend/two.md", "kn_duplicate", "Two")
        with self.assertRaises(RegistryError):
            rebuild_registry(self.vault, "knowledge")
        on_disk = json.loads((self.vault / ".devmind/knowledge-registry.json").read_text())
        self.assertEqual(previous, on_disk)


if __name__ == "__main__":
    unittest.main()
