"""Canonical Learning Case, Evidence, and Knowledge Markdown operations."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .errors import DevMindError
from .ids import new_id
from .markdown import read_markdown, write_markdown
from .project import get_project
from .registry import upsert_registry
from .structure import sync_structure
from .util import absolute_path, utc_now


CASE_SCHEMA = "devmind.learning-case.v1"
EVIDENCE_SCHEMA = "devmind.evidence.v1"
KNOWLEDGE_SCHEMA = "devmind.knowledge.v1"

CASE_STATUSES = {"planned", "active", "paused", "completed", "abandoned"}
CASE_MODES = {"learning", "assist"}
CASE_TRANSITIONS = {
    "planned": {"planned", "active", "abandoned"},
    "active": {"active", "paused", "completed", "abandoned"},
    "paused": {"paused", "active", "completed", "abandoned"},
    "completed": {"completed"},
    "abandoned": {"abandoned"},
}
EVIDENCE_TYPES = {
    "explanation",
    "prediction",
    "diagnosis",
    "practice",
    "reconstruction",
    "transfer",
    "misconception",
    "question",
}
EVIDENCE_SIGNALS = {
    "strong_positive",
    "positive",
    "uncertainty",
    "negative",
    "strong_negative",
}
KNOWLEDGE_STATES = ("unknown", "exposed", "understanding", "applying", "mastered")
CONFIDENCES = {"low", "medium", "high"}
POSITIVE_SIGNALS = {"positive", "strong_positive"}

# Public payload keys and stored enum values stay stable in English, while the
# human-readable Markdown surface is Chinese. The aliases also let v1.0.x
# English notes remain readable and migrate section-by-section when updated.
SECTION_HEADINGS = {
    "Goal": "学习目标",
    "Low-resolution Map": "低分辨率功能图",
    "Verified Feature Flow": "已验证功能链路",
    "Important Files / Symbols": "重要文件与符号",
    "Key Engineering Decisions": "关键工程决策",
    "Knowledge Learned": "已学知识",
    "My Reconstruction": "我的重建",
    "Practice": "实践",
    "Open Gaps": "待补缺口",
    "Evidence Links": "证据链接",
    "Learning Coverage": "学习覆盖与掌握情况",
    "My Mental Model": "我的心智模型",
    "Core Knowledge": "核心知识",
    "Engineering Usage": "工程应用",
    "Connections": "知识关联",
    "Learned From": "学习来源",
    "Learning State": "学习状态",
}
STATE_LABELS = {
    "unknown": "未知",
    "exposed": "已接触",
    "understanding": "理解中",
    "applying": "应用中",
    "mastered": "已掌握",
}
CONFIDENCE_LABELS = {"low": "低", "medium": "中等", "high": "高"}


def create_case(vault: str | Path, data: dict[str, Any]) -> dict[str, Any]:
    root = absolute_path(vault)
    project_id = _required_id(data, "project_source_id", "ps_")
    project = get_project(root, project_id)
    name = _required_string(data, "name")
    case_id = data.get("id") or new_id("lc")
    if not isinstance(case_id, str) or not case_id.startswith("lc_"):
        raise DevMindError("Learning Case id must start with 'lc_'")
    if _find_registry_item(root, "case", case_id):
        raise DevMindError(f"Learning Case already exists: {case_id}")
    feature_evidence = data.get("feature_evidence") or []
    _validate_feature_paths(project, feature_evidence)
    now = utc_now()
    metadata = {
        "schema": CASE_SCHEMA,
        "id": case_id,
        "name": name,
        "project_source_id": project_id,
        "source_commit": data.get("source_commit") or project.get("current_commit"),
        "status": data.get("status", "planned"),
        "mode": data.get("mode", "learning"),
        "scope": data.get("scope") or {"original": [], "expanded": []},
        "feature_evidence": feature_evidence,
        "knowledge_ids": data.get("knowledge_ids") or [],
        "created_at": data.get("created_at", now),
        "updated_at": now,
    }
    _validate_case_metadata(metadata)
    _validate_case_knowledge_refs(root, metadata["knowledge_ids"])
    body = data.get("body") or _case_body(name, data.get("sections") or {})
    path = root / f"cases/{_slug(name)}-{case_id}.md"
    _require_new_canonical_path(path)
    write_markdown(path, metadata, body)
    upsert_registry(root, "case", path)
    return {"id": case_id, "path": path.relative_to(root).as_posix(), "metadata": metadata}


def update_case(vault: str | Path, case_id: str, data: dict[str, Any]) -> dict[str, Any]:
    root = absolute_path(vault)
    path = _canonical_path(root, "case", case_id)
    metadata, body = read_markdown(path)
    previous_status = metadata.get("status")
    immutable = {"schema", "id", "created_at", "project_source_id"}
    forbidden = immutable.intersection(data)
    if forbidden:
        raise DevMindError(f"cannot update immutable Case fields: {', '.join(sorted(forbidden))}")
    metadata.update({key: value for key, value in data.items() if key not in {"body", "sections"}})
    metadata["updated_at"] = utc_now()
    _validate_case_metadata(metadata)
    if metadata["status"] not in CASE_TRANSITIONS.get(previous_status, set()):
        raise DevMindError(
            f"invalid Learning Case transition: {previous_status} → {metadata['status']}"
        )
    project = get_project(root, metadata["project_source_id"])
    _validate_feature_paths(project, metadata["feature_evidence"])
    _validate_case_knowledge_refs(root, metadata["knowledge_ids"])
    if "body" in data:
        body = _required_string(data, "body")
    elif "sections" in data:
        body = _replace_sections(body, data["sections"])
    write_markdown(path, metadata, body)
    upsert_registry(root, "case", path)
    return {"id": case_id, "path": path.relative_to(root).as_posix(), "metadata": metadata}


def get_case(vault: str | Path, case_id: str) -> dict[str, Any]:
    root = absolute_path(vault)
    path = _canonical_path(root, "case", case_id)
    metadata, body = read_markdown(path)
    _validate_case_metadata(metadata)
    project = get_project(root, metadata["project_source_id"])
    _validate_feature_paths(project, metadata["feature_evidence"])
    return {"path": path.relative_to(root).as_posix(), "metadata": metadata, "body": body}


def record_evidence(vault: str | Path, data: dict[str, Any]) -> dict[str, Any]:
    root = absolute_path(vault)
    evidence_type = _required_string(data, "type")
    signal = _required_string(data, "signal")
    attribution = data.get("attribution", "user")
    if evidence_type not in EVIDENCE_TYPES:
        raise DevMindError(f"invalid Evidence type: {evidence_type!r}")
    if signal not in EVIDENCE_SIGNALS:
        raise DevMindError(f"invalid Evidence signal: {signal!r}")
    if attribution not in {"user", "mixed", "ai"}:
        raise DevMindError("Evidence attribution must be user, mixed, or ai")
    if attribution != "user" and signal in POSITIVE_SIGNALS:
        raise DevMindError("AI-authored or mixed work cannot create positive ability Evidence")
    if evidence_type == "question" and signal != "uncertainty":
        raise DevMindError("a user question can only be recorded as uncertainty Evidence")
    if data.get("event") == "silence":
        raise DevMindError("silence is not Evidence")

    case_id = _required_id(data, "learning_case_id", "lc_")
    project_id = _required_id(data, "project_source_id", "ps_")
    case_metadata, _ = read_markdown(_canonical_path(root, "case", case_id))
    project = get_project(root, project_id)
    if case_metadata.get("project_source_id") != project_id:
        raise DevMindError(
            f"Evidence Project Source {project_id} does not match Case {case_id}"
        )
    knowledge_id = data.get("knowledge_id")
    candidate_concept = data.get("candidate_concept")
    if knowledge_id is not None:
        if not isinstance(knowledge_id, str) or not knowledge_id.startswith("kn_"):
            raise DevMindError("knowledge_id must start with 'kn_'")
        _canonical_path(root, "knowledge", knowledge_id)
    elif not isinstance(candidate_concept, str) or not candidate_concept.strip():
        raise DevMindError("Evidence requires knowledge_id or candidate_concept")

    source = data.get("source") or {}
    if not isinstance(source, dict):
        raise DevMindError("Evidence source must be an object")
    relative = source.get("relative_path")
    if relative is not None:
        _validate_project_relative_path(project, relative)
    evidence_id = data.get("id") or new_id("ev")
    if not isinstance(evidence_id, str) or not evidence_id.startswith("ev_"):
        raise DevMindError("Evidence id must start with 'ev_'")
    if _find_registry_item(root, "evidence", evidence_id):
        raise DevMindError(f"Evidence is immutable and already exists: {evidence_id}")
    assessment = _required_string(data, "agent_assessment")
    demonstration = _required_string(data, "user_demonstration")
    verification = _required_string(data, "verification")
    metadata = {
        "schema": EVIDENCE_SCHEMA,
        "id": evidence_id,
        "knowledge_id": knowledge_id,
        "candidate_concept": candidate_concept,
        "learning_case_id": case_id,
        "project_source_id": project_id,
        "type": evidence_type,
        "signal": signal,
        "attribution": attribution,
        "freshness": data.get("freshness", "current"),
        "created_at": data.get("created_at", utc_now()),
        "source": source,
        "agent_assessment": assessment,
    }
    if metadata["freshness"] not in {"current", "stale"}:
        raise DevMindError("Evidence freshness must be current or stale")
    body = (
        f"# 学习证据：{candidate_concept or knowledge_id}\n\n"
        f"## 学习上下文\n{data.get('context', '学习互动')}\n\n"
        f"## 用户表现\n{demonstration}\n\n"
        f"## 助手评估\n{assessment}\n\n"
        f"## 验证方式\n{verification}\n"
    )
    path = root / f"evidence/{evidence_id}.md"
    _require_new_canonical_path(path)
    write_markdown(path, metadata, body)
    upsert_registry(root, "evidence", path)
    case = get_case(root, case_id)
    evidence_links = _section_content(case["body"], "Evidence Links")
    evidence_link = f"- [[{path.stem}|{evidence_id}]]"
    if evidence_link not in evidence_links:
        updated_links = "\n".join(part for part in (evidence_links.rstrip(), evidence_link) if part)
        update_case(root, case_id, {"sections": {"Evidence Links": updated_links}})
    return {"id": evidence_id, "path": path.relative_to(root).as_posix(), "metadata": metadata}


def get_evidence(vault: str | Path, evidence_id: str) -> dict[str, Any]:
    root = absolute_path(vault)
    path = _canonical_path(root, "evidence", evidence_id)
    metadata, body = read_markdown(path)
    return {"path": path.relative_to(root).as_posix(), "metadata": metadata, "body": body}


def consolidate_knowledge(vault: str | Path, data: dict[str, Any]) -> dict[str, Any]:
    root = absolute_path(vault)
    requested_name = _required_string(data, "name")
    existing = find_knowledge(root, requested_name, aliases=data.get("aliases") or [])
    if existing:
        knowledge_id = existing["metadata"]["id"]
        path = root / existing["path"]
        previous, previous_body = read_markdown(path)
        name = previous["name"]
    else:
        name = requested_name
        knowledge_id = data.get("id") or new_id("kn")
        if not isinstance(knowledge_id, str) or not knowledge_id.startswith("kn_"):
            raise DevMindError("Knowledge id must start with 'kn_'")
        if _find_registry_item(root, "knowledge", knowledge_id):
            raise DevMindError(f"Knowledge id already exists: {knowledge_id}")
        previous = None
        previous_body = ""

    evidence_ids = _unique_strings(
        list((previous or {}).get("evidence_ids") or []) + list(data.get("evidence_ids") or []),
        "evidence_ids",
    )
    evidence = [_evidence_metadata(root, evidence_id) for evidence_id in evidence_ids]
    for item in evidence:
        item_knowledge = item.get("knowledge_id")
        candidate = str(item.get("candidate_concept") or "").casefold()
        if item_knowledge not in {None, knowledge_id}:
            raise DevMindError(
                f"Evidence {item['id']} belongs to {item_knowledge}, not {knowledge_id}"
            )
        candidate_names = {
            name.casefold(),
            requested_name.casefold(),
            *(str(alias).casefold() for alias in (previous or {}).get("aliases") or []),
            *(str(alias).casefold() for alias in data.get("aliases") or []),
        }
        if item_knowledge is None and candidate not in candidate_names:
            raise DevMindError(f"Evidence {item['id']} candidate concept does not match {name!r}")

    state = data.get("state", (previous or {}).get("state", "exposed"))
    confidence = data.get("confidence", (previous or {}).get("confidence", "low"))
    _validate_knowledge_estimate(state, confidence, evidence)
    category = data.get("category", (previous or {}).get("category"))
    if not isinstance(category, str) or not category.strip():
        raise DevMindError("Knowledge category is required")
    if previous is not None and category != previous.get("category"):
        raise DevMindError(
            "changing an existing Knowledge category requires moving its Markdown file and rebuilding registries"
        )
    category_path = _validate_category(root, category, allow_new_top_level=data.get("approve_top_level") is True)
    alias_values = list((previous or {}).get("aliases") or []) + list(data.get("aliases") or [])
    if previous is not None and requested_name.casefold() != name.casefold():
        alias_values.append(requested_name)
    aliases = _unique_strings(
        alias_values,
        "aliases",
    )
    aliases = [alias for alias in aliases if alias.casefold() != name.casefold()]
    learned_from = _unique_strings(
        list((previous or {}).get("learned_from") or []) + list(data.get("learning_case_ids") or []),
        "learning_case_ids",
    )
    for case_id in learned_from:
        if not case_id.startswith("lc_"):
            raise DevMindError(f"invalid Learning Case reference: {case_id}")
        _canonical_path(root, "case", case_id)
    relations = data.get("relations", (previous or {}).get("relations") or {"prerequisites": [], "related": []})
    _validate_relations(root, relations, knowledge_id)

    now = utc_now()
    metadata = {
        "schema": KNOWLEDGE_SCHEMA,
        "id": knowledge_id,
        "name": name,
        "aliases": aliases,
        "category": category,
        "state": state,
        "confidence": confidence,
        "last_verified": data.get("last_verified", now),
        "relations": relations,
        "learned_from": learned_from,
        "evidence_ids": evidence_ids,
    }
    mental_model = data.get("mental_model")
    if mental_model is not None and data.get("mental_model_verified") is not True:
        raise DevMindError("My Mental Model can only be updated from verified user-derived text")
    sections = {
        "My Mental Model": mental_model,
        "Core Knowledge": data.get("core_knowledge"),
        "Engineering Usage": data.get("engineering_usage"),
        "Connections": data.get("connections") or _relation_links(root, relations),
        "Learned From": _case_links(root, learned_from),
        "Learning State": f"{STATE_LABELS[state]} · {CONFIDENCE_LABELS[confidence]}置信度",
        "Open Gaps": data.get("open_gaps"),
    }
    body = (
        _knowledge_body(name, sections)
        if previous is None
        else _replace_sections(previous_body, {key: value for key, value in sections.items() if value is not None})
    )
    if previous is None:
        path = category_path / f"{_slug(name)}-{knowledge_id}.md"
        _require_new_canonical_path(path)
    write_markdown(path, metadata, body)
    upsert_registry(root, "knowledge", path)
    for case_id in learned_from:
        case = get_case(root, case_id)
        knowledge_ids = list(case["metadata"].get("knowledge_ids") or [])
        if knowledge_id not in knowledge_ids:
            learned = _section_content(case["body"], "Knowledge Learned")
            knowledge_link = f"- [[{path.stem}|{name}]]"
            updated_learned = "\n".join(
                part for part in (learned.rstrip(), knowledge_link) if part
            )
            update_case(
                root,
                case_id,
                {
                    "knowledge_ids": [*knowledge_ids, knowledge_id],
                    "sections": {"Knowledge Learned": updated_learned},
                },
            )
    sync_structure(root)
    return {
        "id": knowledge_id,
        "path": path.relative_to(root).as_posix(),
        "reused": previous is not None,
        "metadata": metadata,
    }


def get_knowledge(vault: str | Path, knowledge_id: str) -> dict[str, Any]:
    root = absolute_path(vault)
    path = _canonical_path(root, "knowledge", knowledge_id)
    metadata, body = read_markdown(path)
    evidence = [get_evidence(root, evidence_id)["metadata"] for evidence_id in metadata.get("evidence_ids") or []]
    return {
        "path": path.relative_to(root).as_posix(),
        "metadata": metadata,
        "body": body,
        "evidence": evidence,
    }


def find_knowledge(
    vault: str | Path, name: str, *, aliases: list[str] | None = None
) -> dict[str, Any] | None:
    root = absolute_path(vault)
    targets = {name.strip().casefold(), *(alias.strip().casefold() for alias in aliases or [])}
    registry = _load_registry(root, "knowledge")
    matches: list[str] = []
    for knowledge_id, item in registry["items"].items():
        names = {
            str(item.get("name") or "").casefold(),
            *(str(alias).casefold() for alias in item.get("aliases") or []),
        }
        if targets.intersection(names):
            matches.append(knowledge_id)
    if len(matches) > 1:
        raise DevMindError(f"ambiguous Knowledge match for {name!r}: {', '.join(matches)}")
    return get_knowledge(root, matches[0]) if matches else None


def query_knowledge(vault: str | Path, query: str | None = None) -> list[dict[str, Any]]:
    root = absolute_path(vault)
    registry = _load_registry(root, "knowledge")
    needle = (query or "").strip().casefold()
    results: list[dict[str, Any]] = []
    for knowledge_id, item in registry["items"].items():
        haystack = " ".join(
            [str(item.get("name") or ""), *(str(alias) for alias in item.get("aliases") or [])]
        ).casefold()
        if needle and needle not in haystack:
            continue
        results.append(
            {
                "id": knowledge_id,
                "name": item.get("name"),
                "aliases": item.get("aliases") or [],
                "state": item.get("state"),
                "confidence": item.get("confidence"),
                "category": item.get("category"),
                "path": item.get("path"),
            }
        )
    return sorted(results, key=lambda item: str(item["name"]).casefold())


def _validate_knowledge_estimate(
    state: str, confidence: str, evidence: list[dict[str, Any]]
) -> None:
    if state not in KNOWLEDGE_STATES:
        raise DevMindError(f"invalid Knowledge state: {state!r}")
    if confidence not in CONFIDENCES:
        raise DevMindError(f"invalid Knowledge confidence: {confidence!r}")
    current = [item for item in evidence if item.get("freshness") != "stale"]
    positive = [item for item in current if item.get("signal") in POSITIVE_SIGNALS]
    if state == "exposed" and not current:
        raise DevMindError("exposed requires at least one current Evidence item")
    if state == "understanding" and len({item.get("type") for item in positive}) < 2:
        raise DevMindError("understanding requires current positive Evidence of at least two complementary types")
    if state in {"applying", "mastered"}:
        applying = [
            item
            for item in positive
            if item.get("attribution") == "user"
            and item.get("type") in {"practice", "diagnosis", "transfer", "reconstruction"}
        ]
        if not applying:
            raise DevMindError("applying requires user-attributed application Evidence")
    if state == "mastered":
        projects = {item.get("project_source_id") for item in applying}
        if len(projects) < 2:
            raise DevMindError("mastered requires applying/transfer Evidence from at least two projects")
        if not any(item.get("type") == "transfer" for item in applying):
            raise DevMindError("mastered requires verified transfer Evidence")
        if confidence != "high":
            raise DevMindError("mastered requires high confidence")
        if any(item.get("signal") == "strong_negative" for item in current):
            raise DevMindError("mastered cannot have unresolved current strong-negative Evidence")


def _validate_case_metadata(metadata: dict[str, Any]) -> None:
    if metadata.get("schema") != CASE_SCHEMA:
        raise DevMindError("unsupported Learning Case schema")
    _required_id(metadata, "id", "lc_")
    _required_id(metadata, "project_source_id", "ps_")
    _required_string(metadata, "name")
    if metadata.get("status") not in CASE_STATUSES:
        raise DevMindError(f"invalid Learning Case status: {metadata.get('status')!r}")
    if metadata.get("mode") not in CASE_MODES:
        raise DevMindError(f"invalid Learning Case mode: {metadata.get('mode')!r}")
    scope = metadata.get("scope")
    if not isinstance(scope, dict) or not isinstance(scope.get("original"), list) or not isinstance(
        scope.get("expanded"), list
    ):
        raise DevMindError("Learning Case scope requires original and expanded lists")
    if not isinstance(metadata.get("feature_evidence"), list):
        raise DevMindError("Learning Case feature_evidence must be a list")
    if not isinstance(metadata.get("knowledge_ids"), list):
        raise DevMindError("Learning Case knowledge_ids must be a list")


def _validate_knowledge_category_top(root: Path, top: str, allow_new: bool) -> None:
    path = root / "knowledge" / top
    if path.is_dir():
        return
    if not allow_new:
        raise DevMindError(
            f"new top-level knowledge category {top!r} requires explicit user approval"
        )
    path.mkdir(parents=True)


def _validate_category(root: Path, category: str, *, allow_new_top_level: bool) -> Path:
    parts = Path(category).parts
    if not parts or any(part in {"", ".", ".."} for part in parts) or Path(category).is_absolute():
        raise DevMindError(f"invalid Knowledge category: {category!r}")
    _validate_knowledge_category_top(root, parts[0], allow_new_top_level)
    path = root / "knowledge" / Path(*parts)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _validate_relations(root: Path, relations: Any, self_id: str) -> None:
    if not isinstance(relations, dict):
        raise DevMindError("Knowledge relations must be an object")
    for relation in ("prerequisites", "related"):
        values = relations.get(relation, [])
        if not isinstance(values, list):
            raise DevMindError(f"relations.{relation} must be a list")
        for knowledge_id in values:
            if not isinstance(knowledge_id, str) or not knowledge_id.startswith("kn_"):
                raise DevMindError(f"invalid Knowledge relation: {knowledge_id!r}")
            if knowledge_id == self_id:
                raise DevMindError("Knowledge Node cannot relate to itself")
            _canonical_path(root, "knowledge", knowledge_id)


def _validate_case_knowledge_refs(root: Path, knowledge_ids: list[Any]) -> None:
    for knowledge_id in knowledge_ids:
        if not isinstance(knowledge_id, str) or not knowledge_id.startswith("kn_"):
            raise DevMindError(f"invalid Knowledge reference in Case: {knowledge_id!r}")
        _canonical_path(root, "knowledge", knowledge_id)


def _validate_feature_paths(project: dict[str, Any], paths: Any) -> None:
    if not isinstance(paths, list) or len(paths) < 2:
        raise DevMindError("Learning Case requires at least two feature evidence paths")
    for relative in paths:
        _validate_project_relative_path(project, relative)


def _validate_project_relative_path(project: dict[str, Any], relative: Any) -> Path:
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise DevMindError(f"project evidence path must be relative: {relative!r}")
    root = absolute_path(project["path"])
    candidate = (root / relative).resolve(strict=False)
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise DevMindError(f"project evidence path escapes source: {relative}") from exc
    if not candidate.is_file():
        raise DevMindError(f"project evidence path does not exist: {relative}")
    return candidate


def _evidence_metadata(root: Path, evidence_id: str) -> dict[str, Any]:
    if not isinstance(evidence_id, str) or not evidence_id.startswith("ev_"):
        raise DevMindError(f"invalid Evidence reference: {evidence_id!r}")
    metadata, _ = read_markdown(_canonical_path(root, "evidence", evidence_id))
    return metadata


def _canonical_path(root: Path, asset_type: str, asset_id: str) -> Path:
    item = _find_registry_item(root, asset_type, asset_id)
    if item is None:
        raise DevMindError(f"unknown {asset_type} asset: {asset_id}")
    path = (root / item["path"]).resolve(strict=False)
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise DevMindError(f"registry path escapes Vault for {asset_id}") from exc
    if not path.is_file():
        raise DevMindError(f"canonical file is missing for {asset_id}: {path}")
    return path


def _find_registry_item(root: Path, asset_type: str, asset_id: str) -> dict[str, Any] | None:
    return _load_registry(root, asset_type)["items"].get(asset_id)


def _load_registry(root: Path, asset_type: str) -> dict[str, Any]:
    filename = {"knowledge": "knowledge", "case": "case", "evidence": "evidence"}[asset_type]
    path = root / f".devmind/{filename}-registry.json"
    try:
        registry = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DevMindError(f"cannot read {asset_type} registry {path}: {exc}") from exc
    if not isinstance(registry.get("items"), dict):
        raise DevMindError(f"invalid {asset_type} registry: {path}")
    return registry


def _required_string(data: dict[str, Any], field: str) -> str:
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise DevMindError(f"{field} must be a non-empty string")
    return value.strip()


def _required_id(data: dict[str, Any], field: str, prefix: str) -> str:
    value = data.get(field)
    if not isinstance(value, str) or not value.startswith(prefix):
        raise DevMindError(f"{field} must start with {prefix!r}")
    return value


def _unique_strings(values: list[Any], field: str) -> list[str]:
    if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
        raise DevMindError(f"{field} must be a list of strings")
    return list(dict.fromkeys(values))


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return slug[:60] or "asset"


def _require_new_canonical_path(path: Path) -> None:
    if path.exists() or path.is_symlink():
        raise DevMindError(
            f"canonical path already exists and will not be overwritten: {path}; rebuild registries first"
        )


def _case_body(name: str, sections: dict[str, Any]) -> str:
    defaults = (
        "Goal",
        "Low-resolution Map",
        "Verified Feature Flow",
        "Important Files / Symbols",
        "Key Engineering Decisions",
        "Knowledge Learned",
        "Learning Coverage",
        "My Reconstruction",
        "Practice",
        "Open Gaps",
        "Evidence Links",
    )
    return f"# {name}\n\n" + "\n\n".join(
        f"## {_canonical_heading(heading)}\n{_section_value(sections, heading)}"
        for heading in defaults
    ) + "\n"


def _knowledge_body(name: str, sections: dict[str, Any]) -> str:
    headings = (
        "My Mental Model",
        "Core Knowledge",
        "Engineering Usage",
        "Connections",
        "Learned From",
        "Learning State",
        "Open Gaps",
    )
    return f"# {name}\n\n" + "\n\n".join(
        f"## {_canonical_heading(heading)}\n{_section_value(sections, heading)}"
        for heading in headings
    ) + "\n"


def _replace_sections(body: str, sections: Any) -> str:
    if not isinstance(sections, dict) or any(
        not isinstance(key, str) or not isinstance(value, str) for key, value in sections.items()
    ):
        raise DevMindError("sections must be an object of string values")
    result = body.rstrip() + "\n"
    for heading, value in sections.items():
        canonical = _canonical_heading(heading)
        aliases = _heading_aliases(heading)
        alternatives = "|".join(re.escape(alias) for alias in aliases)
        pattern = re.compile(
            rf"(?ms)^## (?:{alternatives})\s*\n.*?(?=^## |\Z)"
        )
        replacement = f"## {canonical}\n{value.rstrip()}\n\n"
        if pattern.search(result):
            result = pattern.sub(replacement, result, count=1)
        else:
            result = result.rstrip() + f"\n\n{replacement}"
    return result.rstrip() + "\n"


def _section_content(body: str, heading: str) -> str:
    alternatives = "|".join(re.escape(alias) for alias in _heading_aliases(heading))
    match = re.search(
        rf"(?ms)^## (?:{alternatives})\s*\n(.*?)(?=^## |\Z)",
        body,
    )
    return match.group(1).strip() if match else ""


def _canonical_heading(heading: str) -> str:
    return SECTION_HEADINGS.get(heading, heading)


def _heading_aliases(heading: str) -> tuple[str, ...]:
    canonical = _canonical_heading(heading)
    aliases = [canonical, heading]
    aliases.extend(
        english for english, chinese in SECTION_HEADINGS.items() if chinese == canonical
    )
    return tuple(dict.fromkeys(aliases))


def _section_value(sections: dict[str, Any], heading: str) -> str:
    for alias in _heading_aliases(heading):
        value = sections.get(alias)
        if value is not None:
            return str(value)
    return ""


def _case_links(root: Path, case_ids: list[str]) -> str:
    links = []
    for case_id in case_ids:
        item = _find_registry_item(root, "case", case_id)
        if item:
            links.append(f"- [[{Path(item['path']).stem}|{item.get('name') or case_id}]]")
    return "\n".join(links)


def _relation_links(root: Path, relations: dict[str, Any]) -> str:
    lines: list[str] = []
    for label, key in (("前置知识", "prerequisites"), ("相关知识", "related")):
        links = []
        for knowledge_id in relations.get(key, []):
            item = _find_registry_item(root, "knowledge", knowledge_id)
            if item:
                links.append(f"[[{Path(item['path']).stem}|{item.get('name') or knowledge_id}]]")
        if links:
            lines.append(f"- {label}: " + ", ".join(links))
    return "\n".join(lines)
