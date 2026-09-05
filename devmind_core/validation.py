"""Read-only whole-Vault validation and cross-reference audit."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .analysis import read_project_index
from .assets import (
    CASE_MODES,
    CASE_SCHEMA,
    CASE_STATUSES,
    CONFIDENCES,
    EVIDENCE_SCHEMA,
    EVIDENCE_SIGNALS,
    EVIDENCE_TYPES,
    KNOWLEDGE_SCHEMA,
    KNOWLEDGE_STATES,
    KNOWLEDGE_DOCUMENT_KINDS,
    _validate_managed_regions,
)
from .errors import DevMindError
from .frontmatter import read_frontmatter
from .markdown import read_markdown
from .learning_state import ASSESSMENT_RESULTS, CONCEPT_STAGES, SOURCE_EXPOSURE_LEVELS
from .project import get_project, list_projects
from .registry import build_registry
from .session import SESSION_SCHEMA, SESSION_STATUSES, list_sessions
from .util import absolute_path


def validate_vault(vault: str | Path) -> dict[str, Any]:
    root = absolute_path(vault)
    errors: list[str] = []
    warnings: list[str] = []
    registries: dict[str, dict[str, Any]] = {}
    for asset_type in ("knowledge", "case", "evidence"):
        try:
            registries[asset_type] = build_registry(root, asset_type)
        except DevMindError as exc:
            errors.append(str(exc))
            registries[asset_type] = {"items": {}}

    projects: dict[str, dict[str, Any]] = {}
    try:
        projects = {item["id"]: item for item in list_projects(root)}
    except DevMindError as exc:
        errors.append(str(exc))

    metadata: dict[str, dict[str, Any]] = {}
    for asset_type, registry in registries.items():
        for asset_id, item in registry["items"].items():
            try:
                metadata[asset_id] = read_frontmatter(root / item["path"])
            except DevMindError as exc:
                errors.append(str(exc))

    for knowledge_id in registries["knowledge"]["items"]:
        item = metadata.get(knowledge_id, {})
        _required(item, knowledge_id, "name", "category", "state", "confidence", "relations", "learned_from", errors=errors)
        if item.get("schema") != KNOWLEDGE_SCHEMA:
            errors.append(f"{knowledge_id}: invalid Knowledge schema")
        if item.get("state") not in KNOWLEDGE_STATES:
            errors.append(f"{knowledge_id}: invalid state {item.get('state')!r}")
        if item.get("confidence") not in CONFIDENCES:
            errors.append(f"{knowledge_id}: invalid confidence {item.get('confidence')!r}")
        document_kind = item.get("document_kind", "concept")
        if document_kind not in KNOWLEDGE_DOCUMENT_KINDS:
            errors.append(f"{knowledge_id}: invalid document_kind {document_kind!r}")
        if document_kind == "learning_topic":
            session_ids = item.get("learning_session_ids")
            if not isinstance(session_ids, list) or not session_ids:
                errors.append(f"{knowledge_id}: learning-topic document requires Learning Sessions")
            if not isinstance(item.get("concept_progress", []), list):
                errors.append(f"{knowledge_id}: concept_progress must be a list")
            content_revision = item.get("content_revision")
            learning_blocks = item.get("learning_blocks")
            if content_revision is None and learning_blocks is None:
                warnings.append(
                    f"{knowledge_id}: legacy learning-topic document has no block model"
                )
            elif not isinstance(content_revision, int) or content_revision < 0:
                errors.append(f"{knowledge_id}: invalid content_revision")
            elif not isinstance(learning_blocks, list):
                errors.append(f"{knowledge_id}: learning_blocks must be a list")
            else:
                try:
                    _, body = read_markdown(
                        root / registries["knowledge"]["items"][knowledge_id]["path"]
                    )
                    _validate_managed_regions(body, item, learning_blocks)
                except DevMindError as exc:
                    errors.append(f"{knowledge_id}: {exc}")
        for case_id in item.get("learned_from") or []:
            if case_id not in registries["case"]["items"]:
                errors.append(f"{knowledge_id}: missing learned_from Case {case_id}")
        evidence_items = []
        for evidence_id in item.get("evidence_ids") or []:
            if evidence_id not in registries["evidence"]["items"]:
                errors.append(f"{knowledge_id}: missing Evidence {evidence_id}")
            else:
                evidence_items.append(metadata.get(evidence_id, {}))
        current = [item for item in evidence_items if item.get("freshness") != "stale"]
        positive = [
            item for item in current if item.get("signal") in {"positive", "strong_positive"}
        ]
        if item.get("state") == "exposed" and not current:
            errors.append(f"{knowledge_id}: exposed requires current Evidence")
        if item.get("state") == "understanding" and len(
            {evidence.get("type") for evidence in positive}
        ) < 2:
            errors.append(f"{knowledge_id}: understanding lacks complementary positive Evidence")
        if item.get("state") in {"applying", "mastered"} and not any(
            evidence.get("attribution") == "user"
            and evidence.get("type") in {"practice", "diagnosis", "transfer", "reconstruction"}
            for evidence in positive
        ):
            errors.append(f"{knowledge_id}: applying state lacks user application Evidence")
        if item.get("state") == "mastered":
            applying = [
                evidence
                for evidence in evidence_items
                if evidence.get("signal") in {"positive", "strong_positive"}
                and evidence.get("attribution") == "user"
                and evidence.get("type") in {"practice", "diagnosis", "transfer", "reconstruction"}
                and evidence.get("freshness") != "stale"
            ]
            if len({evidence.get("project_source_id") for evidence in applying}) < 2:
                errors.append(f"{knowledge_id}: mastered invariant lacks two project contexts")
            if not any(evidence.get("type") == "transfer" for evidence in applying):
                errors.append(f"{knowledge_id}: mastered invariant lacks transfer Evidence")
            if item.get("confidence") != "high":
                errors.append(f"{knowledge_id}: mastered invariant requires high confidence")
            if any(evidence.get("signal") == "strong_negative" for evidence in current):
                errors.append(f"{knowledge_id}: mastered invariant has unresolved contradiction")

    for case_id in registries["case"]["items"]:
        item = metadata.get(case_id, {})
        _required(
            item,
            case_id,
            "name",
            "project_source_id",
            "status",
            "mode",
            "scope",
            "feature_evidence",
            "knowledge_ids",
            errors=errors,
        )
        if item.get("schema") != CASE_SCHEMA:
            errors.append(f"{case_id}: invalid Learning Case schema")
        if item.get("status") not in CASE_STATUSES:
            errors.append(f"{case_id}: invalid status {item.get('status')!r}")
        if item.get("mode") not in CASE_MODES:
            errors.append(f"{case_id}: invalid mode {item.get('mode')!r}")
        if item.get("project_source_id") not in projects:
            errors.append(f"{case_id}: missing Project Source {item.get('project_source_id')}")
        for knowledge_id in item.get("knowledge_ids") or []:
            if knowledge_id not in registries["knowledge"]["items"]:
                errors.append(f"{case_id}: missing Knowledge {knowledge_id}")

    for evidence_id in registries["evidence"]["items"]:
        item = metadata.get(evidence_id, {})
        _required(
            item,
            evidence_id,
            "learning_case_id",
            "project_source_id",
            "type",
            "signal",
            "freshness",
            "created_at",
            "agent_assessment",
            errors=errors,
        )
        if item.get("schema") != EVIDENCE_SCHEMA:
            errors.append(f"{evidence_id}: invalid Evidence schema")
        if item.get("type") not in EVIDENCE_TYPES:
            errors.append(f"{evidence_id}: invalid type {item.get('type')!r}")
        if item.get("signal") not in EVIDENCE_SIGNALS:
            errors.append(f"{evidence_id}: invalid signal {item.get('signal')!r}")
        if item.get("learning_case_id") not in registries["case"]["items"]:
            errors.append(f"{evidence_id}: missing Learning Case {item.get('learning_case_id')}")
        if item.get("project_source_id") not in projects:
            errors.append(f"{evidence_id}: missing Project Source {item.get('project_source_id')}")
        case_metadata = metadata.get(str(item.get("learning_case_id")), {})
        if case_metadata and case_metadata.get("project_source_id") != item.get("project_source_id"):
            errors.append(f"{evidence_id}: Project Source does not match its Learning Case")
        knowledge_id = item.get("knowledge_id")
        candidate = item.get("candidate_concept")
        if knowledge_id is not None and knowledge_id not in registries["knowledge"]["items"]:
            errors.append(f"{evidence_id}: missing Knowledge {knowledge_id}")
        if knowledge_id is None and not candidate:
            errors.append(f"{evidence_id}: requires knowledge_id or candidate_concept")
        if item.get("attribution") != "user" and item.get("signal") in {"positive", "strong_positive"}:
            errors.append(f"{evidence_id}: AI/mixed work cannot be positive ability Evidence")

    session_count = 0
    try:
        sessions = list_sessions(root)
        session_count = len(sessions)
        for session in sessions:
            session_id = session.get("id", "<session>")
            if session.get("schema") != SESSION_SCHEMA:
                errors.append(f"{session_id}: invalid Learning Session schema")
            if session.get("status") not in SESSION_STATUSES:
                errors.append(f"{session_id}: invalid Learning Session status")
            if session.get("learning_case_id") not in registries["case"]["items"]:
                errors.append(f"{session_id}: missing Learning Case {session.get('learning_case_id')}")
            if session.get("project_source_id") not in projects:
                errors.append(f"{session_id}: missing Project Source {session.get('project_source_id')}")
            case_item = metadata.get(str(session.get("learning_case_id")), {})
            if case_item and case_item.get("project_source_id") != session.get("project_source_id"):
                errors.append(f"{session_id}: Project Source does not match its Learning Case")
            session_knowledge_id = session.get("knowledge_document_id")
            session_knowledge_ids = session.get("knowledge_document_ids") or ([] if not session_knowledge_id else [session_knowledge_id])
            if session_knowledge_id and session_knowledge_id not in session_knowledge_ids:
                errors.append(f"{session_id}: knowledge_document_ids omits the primary Knowledge document")
            for attached_id in session_knowledge_ids:
                if attached_id not in registries["knowledge"]["items"]:
                    errors.append(f"{session_id}: missing Knowledge document {attached_id}")
                    continue
                document = metadata.get(attached_id, {})
                if document.get("document_kind") != "learning_topic":
                    errors.append(
                        f"{session_id}: Knowledge document {attached_id} is not learning_topic"
                    )
                if session_id not in (document.get("learning_session_ids") or []):
                    errors.append(
                        f"{session_id}: Knowledge document {attached_id} does not link back to the Session"
                    )
                if case_item and attached_id not in (case_item.get("knowledge_ids") or []):
                    errors.append(
                        f"{session_id}: Case does not link its Session Knowledge document {attached_id}"
                    )
            coverage = session.get("coverage_ledger") or []
            for index, concept in enumerate(coverage):
                prefix = f"{session_id}: coverage[{index}]"
                if not isinstance(concept, dict) or not isinstance(concept.get("concept"), str):
                    errors.append(f"{prefix} is invalid")
                    continue
                if concept.get("stage") not in CONCEPT_STAGES:
                    errors.append(f"{prefix} has invalid stage {concept.get('stage')!r}")
                knowledge_id = concept.get("knowledge_id")
                if knowledge_id and knowledge_id not in registries["knowledge"]["items"]:
                    errors.append(f"{prefix} references missing Knowledge {knowledge_id}")
                if knowledge_id and case_item and knowledge_id not in (case_item.get("knowledge_ids") or []):
                    errors.append(f"{prefix} Knowledge {knowledge_id} is not linked from its Case")
                if session_knowledge_ids and knowledge_id not in session_knowledge_ids:
                    errors.append(
                        f"{prefix} references Knowledge {knowledge_id}, which is not attached to the Session"
                    )
                if knowledge_id and session_knowledge_ids and knowledge_id in session_knowledge_ids and (
                    not isinstance(concept.get("heading_path"), list)
                    or not concept.get("heading_path")
                ):
                    errors.append(f"{prefix} requires a semantic heading_path")
                visible_teaching_verified = concept.get("visible_teaching_verified", False)
                if not isinstance(visible_teaching_verified, bool):
                    errors.append(f"{prefix} visible_teaching_verified must be a boolean")
                block_ids = concept.get("block_ids") or []
                if not isinstance(block_ids, list):
                    errors.append(f"{prefix} block_ids must be a list")
                elif knowledge_id in metadata:
                    known_blocks = {
                        block.get("id")
                        for block in (metadata[knowledge_id].get("learning_blocks") or [])
                        if isinstance(block, dict)
                    }
                    for block_id in block_ids:
                        if block_id not in known_blocks:
                            errors.append(f"{prefix} references missing teaching block {block_id}")
                assessment = concept.get("assessment")
                if assessment is not None:
                    if not isinstance(assessment, dict) or assessment.get("result") not in ASSESSMENT_RESULTS:
                        errors.append(f"{prefix} has invalid assessment")
                    else:
                        for evidence_id in assessment.get("evidence_ids") or []:
                            if evidence_id not in registries["evidence"]["items"]:
                                errors.append(f"{prefix} references missing Evidence {evidence_id}")
            for index, exposure in enumerate(session.get("source_exposure") or []):
                if not isinstance(exposure, dict) or exposure.get("level") not in SOURCE_EXPOSURE_LEVELS:
                    errors.append(f"{session_id}: source_exposure[{index}] is invalid")
                if exposure.get("line_count") is not None and exposure.get("line_count", 0) > 100:
                    errors.append(f"{session_id}: source_exposure[{index}] exceeds 100 lines")
            if session.get("status") == "completed" and not coverage:
                checkpoint = session.get("last_checkpoint") or {}
                message = f"{session_id}: completed Session has no learning coverage"
                if checkpoint.get("kind") == "completion":
                    errors.append(message)
                else:
                    warnings.append(message + " (legacy Session; backfill when revisited)")
    except DevMindError as exc:
        errors.append(str(exc))

    indexed_projects = 0
    for project_id in projects:
        try:
            read_project_index(root, project_id)
            indexed_projects += 1
        except DevMindError as exc:
            if "is missing" in str(exc):
                warnings.append(str(exc))
            else:
                errors.append(str(exc))

    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "counts": {
            "knowledge": len(registries["knowledge"]["items"]),
            "cases": len(registries["case"]["items"]),
            "evidence": len(registries["evidence"]["items"]),
            "projects": len(projects),
            "project_indexes": indexed_projects,
            "sessions": session_count,
        },
    }


def require_valid_vault(vault: str | Path) -> dict[str, Any]:
    report = validate_vault(vault)
    if not report["valid"]:
        preview = "; ".join(report["errors"][:5])
        raise DevMindError(f"Vault validation failed: {preview}")
    return report


def _required(
    item: dict[str, Any], asset_id: str, *fields: str, errors: list[str]
) -> None:
    for field in fields:
        if field not in item or item[field] is None:
            errors.append(f"{asset_id}: missing required field {field}")
