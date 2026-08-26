"""Vault layout constants shared by initialization and indexing."""

from __future__ import annotations

DEFAULT_KNOWLEDGE_CATEGORIES = (
    "fundamentals",
    "frontend",
    "backend",
    "ai",
    "engineering",
)

VAULT_DIRECTORIES = (
    *(f"knowledge/{category}" for category in DEFAULT_KNOWLEDGE_CATEGORIES),
    "cases",
    "evidence",
    "learning/sessions",
    ".devmind/projects",
    ".devmind/state",
)

REGISTRY_TYPES = {
    "knowledge": {
        "directory": "knowledge",
        "registry": ".devmind/knowledge-registry.json",
        "schema": "devmind.knowledge.v1",
        "registry_schema": "devmind.knowledge-registry.v1",
        "prefix": "kn_",
    },
    "case": {
        "directory": "cases",
        "registry": ".devmind/case-registry.json",
        "schema": "devmind.learning-case.v1",
        "registry_schema": "devmind.case-registry.v1",
        "prefix": "lc_",
    },
    "evidence": {
        "directory": "evidence",
        "registry": ".devmind/evidence-registry.json",
        "schema": "devmind.evidence.v1",
        "registry_schema": "devmind.evidence-registry.v1",
        "prefix": "ev_",
    },
}
