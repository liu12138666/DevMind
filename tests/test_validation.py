from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from devmind_core.analysis import analyze_project
from devmind_core.assets import consolidate_knowledge, record_evidence
from devmind_core.markdown import read_markdown, write_markdown
from devmind_core.project import register_project, resolve_project
from devmind_core.registry import rebuild_registry
from devmind_core.validation import validate_vault
from devmind_core.vault import initialize_vault
from devmind_core.workflow import start_learning_case


class ValidationTests(unittest.TestCase):
    def test_validator_detects_mastered_invariant_corruption(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            vault = root / "vault"
            initialize_vault(vault)
            project = root / "project"
            files = {
                "routes/items.ts": 'router.post("/items", createItem);',
                "services/item.ts": "function createItem(x) { return saveItem(x); }",
            }
            for relative, content in files.items():
                path = project / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
            source = register_project(vault, resolve_project(project, vault))
            index = analyze_project(vault, source["id"])
            feature = next(item for item in index["feature_inventory"] if item["status"] == "verified")
            case = start_learning_case(vault, source["id"], feature["id"])["case"]
            knowledge = consolidate_knowledge(
                vault,
                {
                    "name": "Atomicity",
                    "category": "backend/database",
                    "state": "unknown",
                    "confidence": "low",
                    "learning_case_ids": [case["id"]],
                },
            )
            path = vault / knowledge["path"]
            metadata, body = read_markdown(path)
            metadata["state"] = "mastered"
            metadata["confidence"] = "high"
            write_markdown(path, metadata, body)
            rebuild_registry(vault, "knowledge")
            report = validate_vault(vault)
            self.assertFalse(report["valid"])
            self.assertTrue(any("mastered invariant" in error for error in report["errors"]))

    def test_validator_reports_required_fields_and_cross_reference_failures(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            vault = root / "vault"
            initialize_vault(vault)
            project = root / "project"
            for relative, content in {
                "routes/items.ts": 'router.post("/items", createItem);',
                "services/item.ts": "function createItem(x) { return saveItem(x); }",
            }.items():
                path = project / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
            source = register_project(vault, resolve_project(project, vault))
            index = analyze_project(vault, source["id"])
            feature = next(item for item in index["feature_inventory"] if item["status"] == "verified")
            case = start_learning_case(vault, source["id"], feature["id"])["case"]
            knowledge = consolidate_knowledge(
                vault,
                {
                    "name": "Atomicity",
                    "category": "backend/database",
                    "state": "unknown",
                    "confidence": "low",
                    "learning_case_ids": [case["id"]],
                },
            )
            evidence = record_evidence(
                vault,
                {
                    "knowledge_id": knowledge["id"],
                    "learning_case_id": case["id"],
                    "project_source_id": source["id"],
                    "type": "explanation",
                    "signal": "positive",
                    "source": {"relative_path": "services/item.ts"},
                    "user_demonstration": "Explained atomicity.",
                    "agent_assessment": "Correct.",
                    "verification": "Matched source.",
                },
            )

            knowledge_path = vault / knowledge["path"]
            knowledge_metadata, knowledge_body = read_markdown(knowledge_path)
            del knowledge_metadata["name"]
            write_markdown(knowledge_path, knowledge_metadata, knowledge_body)

            case_path = vault / case["path"]
            case_metadata, case_body = read_markdown(case_path)
            case_metadata["project_source_id"] = "ps_missing"
            case_metadata["knowledge_ids"] = ["kn_missing"]
            write_markdown(case_path, case_metadata, case_body)

            evidence_path = vault / evidence["path"]
            evidence_metadata, evidence_body = read_markdown(evidence_path)
            evidence_metadata["learning_case_id"] = "lc_missing"
            evidence_metadata["project_source_id"] = "ps_missing"
            evidence_metadata["knowledge_id"] = "kn_missing"
            write_markdown(evidence_path, evidence_metadata, evidence_body)
            for asset_type in ("knowledge", "case", "evidence"):
                rebuild_registry(vault, asset_type)

            report = validate_vault(vault)
            self.assertFalse(report["valid"])
            joined = "\n".join(report["errors"])
            self.assertIn("missing required field name", joined)
            self.assertIn("missing Project Source ps_missing", joined)
            self.assertIn("missing Knowledge kn_missing", joined)
            self.assertIn("missing Learning Case lc_missing", joined)


if __name__ == "__main__":
    unittest.main()
