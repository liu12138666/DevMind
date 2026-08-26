from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from devmind_core.analysis import analyze_project, index_path, write_project_index
from devmind_core.errors import DevMindError
from devmind_core.project import register_project, resolve_project
from devmind_core.vault import initialize_vault


class AnalysisTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.vault = self.root / "vault"
        initialize_vault(self.vault)
        self.project = self.root / "fixture"
        self._create_fixture(self.project)
        self.source = register_project(self.vault, resolve_project(self.project, self.vault))

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _create_fixture(self, root: Path) -> None:
        files = {
            "package.json": json.dumps(
                {"dependencies": {"express": "latest", "react": "latest", "postgres": "latest"}}
            ),
            "server/routes/orders.ts": 'router.post("/orders", createOrder);\n',
            "server/services/order-service.ts": "export function createOrder(order) { return saveOrder(order); }\n",
            "server/db/order-model.ts": "export const orders = table('orders');\n",
            "web/pages/orders.tsx": "export const submitOrder = data => fetch('/orders', {method: 'POST'});\n",
            "tests/orders.test.ts": "test('creates an order through POST /orders', () => {});\n",
            "README.md": "# Shop\n\nFeature: Export invoices\n",
        }
        for relative, content in files.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")

    def test_inventory_contains_only_verified_code_feature_and_marked_doc_claim(self) -> None:
        index = analyze_project(self.vault, self.source["id"])
        by_name = {feature["name"]: feature for feature in index["feature_inventory"]}
        self.assertEqual("verified", by_name["POST /orders"]["status"])
        evidence_kinds = {item["kind"] for item in by_name["POST /orders"]["evidence"]}
        self.assertTrue({"api_route", "service", "persistence", "frontend", "test"} <= evidence_kinds)
        self.assertEqual("high", by_name["POST /orders"]["learning_value"])
        self.assertEqual("处理真实项目端点 `POST /orders`", by_name["POST /orders"]["goal"])
        self.assertIn("前端", by_name["POST /orders"]["flow_summary"])
        self.assertIn("已验证证据类型", by_name["POST /orders"]["learning_value_reason"])
        self.assertEqual("documented_unverified", by_name["Export invoices"]["status"])
        self.assertIn("文档声明", by_name["Export invoices"]["learning_value_reason"])
        self.assertNotIn("Delete users", by_name)
        self.assertEqual(
            ["POST /orders", "Export invoices"],
            [feature["name"] for feature in index["feature_inventory"]],
        )

    def test_deleted_project_index_can_be_rebuilt_from_source(self) -> None:
        first = analyze_project(self.vault, self.source["id"])
        path = index_path(self.vault, self.source["id"])
        path.unlink()
        second = analyze_project(self.vault, self.source["id"])
        self.assertTrue(path.is_file())
        for field in ("structure", "major_modules", "stack_facts", "feature_inventory"):
            self.assertEqual(first[field], second[field], field)

    def test_agent_authored_index_rejects_nonexistent_feature_evidence(self) -> None:
        with self.assertRaisesRegex(DevMindError, "does not exist"):
            write_project_index(
                self.vault,
                self.source["id"],
                {
                    "feature_inventory": [
                        {
                            "id": "feature_invented",
                            "name": "Delete users",
                            "status": "verified",
                            "evidence": [
                                {"relative_path": "missing/route.ts", "kind": "api_route"},
                                {"relative_path": "missing/service.ts", "kind": "service"},
                            ],
                        }
                    ]
                },
            )


if __name__ == "__main__":
    unittest.main()
