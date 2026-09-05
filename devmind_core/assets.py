"""Canonical Learning Case, Evidence, and Knowledge Markdown operations."""

from __future__ import annotations

import json
import hashlib
import re
import unicodedata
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
KNOWLEDGE_DOCUMENT_KINDS = {"concept", "learning_topic"}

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

PREVIEW_HEADING = "快速预览"
PREVIEW_START = "<!-- devmind:preview:start -->"
PREVIEW_END = "<!-- devmind:preview:end -->"
BLOCK_START_TEMPLATE = '<!-- devmind:block:start id="{block_id}" -->'
BLOCK_END = "<!-- devmind:block:end -->"
BLOCK_ID_PATTERN = re.compile(r"^tb_[A-Za-z0-9]+$")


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

    state = data.get("state", (previous or {}).get("state", "unknown"))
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
    input_cases = _knowledge_case_ids(data)
    learned_from = _unique_strings(
        list((previous or {}).get("learned_from") or []) + input_cases,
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
        "document_kind": (previous or {}).get("document_kind", "concept"),
        "learning_session_ids": (previous or {}).get("learning_session_ids", []),
        "concept_progress": (previous or {}).get("concept_progress", []),
    }
    if previous and previous.get("created_at"):
        metadata["created_at"] = previous["created_at"]
    if metadata["document_kind"] == "learning_topic":
        metadata["updated_at"] = now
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
    if metadata["document_kind"] == "learning_topic":
        if any(
            data.get(field) is not None
            for field in ("mental_model", "core_knowledge", "engineering_usage", "connections", "open_gaps")
        ):
            raise DevMindError(
                "learning-topic Knowledge content must be updated with knowledge section-upsert"
            )
        body = previous_body
    else:
        body = (
            _knowledge_body(name, sections)
            if previous is None
            else _replace_sections(
                previous_body,
                {key: value for key, value in sections.items() if value is not None},
            )
        )
    if previous is None:
        path = category_path / _knowledge_filename(name)
        _require_new_canonical_path(path)
    write_markdown(path, metadata, body)
    upsert_registry(root, "knowledge", path)
    for case_id in learned_from:
        _link_knowledge_to_case(root, case_id, knowledge_id, path, name)
    sync_structure(root)
    return {
        "id": knowledge_id,
        "path": path.relative_to(root).as_posix(),
        "reused": previous is not None,
        "metadata": metadata,
    }


def create_or_attach_session_knowledge(
    vault: str | Path,
    *,
    learning_session_id: str,
    learning_case_id: str,
    name: str,
    category: str = "engineering",
    aliases: list[str] | None = None,
    knowledge_id: str | None = None,
) -> dict[str, Any]:
    """Create or reuse a topic document attached to a Learning Session."""

    root = absolute_path(vault)
    _validate_prefixed_id(learning_session_id, "ls_", "learning_session_id")
    _validate_prefixed_id(learning_case_id, "lc_", "learning_case_id")
    title = _required_chinese_title(name)
    case = get_case(root, learning_case_id)
    category_path = _validate_category(root, category, allow_new_top_level=False)

    existing = get_knowledge(root, knowledge_id) if knowledge_id else find_knowledge(
        root, title, aliases=aliases or []
    )
    now = utc_now()
    if existing:
        metadata = dict(existing["metadata"])
        if metadata.get("document_kind", "concept") != "learning_topic":
            raise DevMindError(
                f"Knowledge {metadata['id']} is a legacy concept node; choose a distinct topic title "
                "or migrate it explicitly"
            )
        path = root / existing["path"]
        body = _ensure_preview_region(existing["body"])
        session_ids = _unique_strings(
            list(metadata.get("learning_session_ids") or []) + [learning_session_id],
            "learning_session_ids",
        )
        learned_from = _unique_strings(
            list(metadata.get("learned_from") or []) + [learning_case_id],
            "learning_case_ids",
        )
        metadata.update(
            {
                "learning_session_ids": session_ids,
                "learned_from": learned_from,
                "updated_at": now,
            }
        )
        metadata.setdefault("content_revision", 0)
        metadata.setdefault("learning_blocks", [])
        metadata["managed_preview_hash"] = _content_hash(_preview_content(body))
        write_markdown(path, metadata, body)
        upsert_registry(root, "knowledge", path)
        reused = True
    else:
        identifier = knowledge_id or new_id("kn")
        _validate_prefixed_id(identifier, "kn_", "Knowledge id")
        if _find_registry_item(root, "knowledge", identifier):
            raise DevMindError(f"Knowledge id already exists: {identifier}")
        metadata = {
            "schema": KNOWLEDGE_SCHEMA,
            "id": identifier,
            "name": title,
            "aliases": _unique_strings(aliases or [], "aliases"),
            "category": category,
            "state": "unknown",
            "confidence": "low",
            "last_verified": now,
            "relations": {"prerequisites": [], "related": []},
            "learned_from": [learning_case_id],
            "evidence_ids": [],
            "document_kind": "learning_topic",
            "learning_session_ids": [learning_session_id],
            "concept_progress": [],
            "content_revision": 0,
            "learning_blocks": [],
            "managed_preview_hash": _content_hash(""),
            "created_at": now,
            "updated_at": now,
        }
        path = category_path / _knowledge_filename(title)
        _require_new_canonical_path(path)
        scope = str(case["metadata"].get("name") or title)
        source_commit = str(case["metadata"].get("source_commit") or "未记录")
        body = (
            f"# {title}\n\n"
            f"> 学习范围：{scope}  \n"
            f"> 项目版本：`{source_commit}`\n\n"
            f"## {PREVIEW_HEADING}\n\n"
            f"{PREVIEW_START}\n"
            f"{PREVIEW_END}\n"
        )
        write_markdown(path, metadata, body)
        upsert_registry(root, "knowledge", path)
        reused = False
    _link_knowledge_to_case(root, case["metadata"]["id"], metadata["id"], path, title)
    sync_structure(root)
    return {
        "id": metadata["id"],
        "path": path.relative_to(root).as_posix(),
        "reused": reused,
        "metadata": metadata,
    }


def upsert_knowledge_section(
    vault: str | Path,
    knowledge_id: str,
    *,
    learning_session_id: str,
    heading_path: list[str],
    content: str | None = None,
    teaching_markdown: str | None = None,
    preview_summary: str | None = None,
    block_id: str | None = None,
    concept: str | None = None,
    expected_revision: int | None = None,
    expected_content_hash: str | None = None,
    source_refs: list[dict[str, str]] | None = None,
    source_commit: str | None = None,
) -> dict[str, Any]:
    root = absolute_path(vault)
    knowledge = get_knowledge(root, knowledge_id)
    metadata = dict(knowledge["metadata"])
    if metadata.get("document_kind") != "learning_topic":
        raise DevMindError("knowledge section-upsert requires a learning-topic Knowledge document")
    if learning_session_id not in (metadata.get("learning_session_ids") or []):
        raise DevMindError(
            f"Learning Session {learning_session_id} is not attached to Knowledge {knowledge_id}"
        )
    normalized_path = _validate_heading_path(heading_path)
    raw_content = teaching_markdown if teaching_markdown is not None else content
    normalized_content = _required_chinese_text(raw_content, "teaching_markdown")
    explicit_preview = preview_summary is not None
    normalized_preview = _preview_summary(preview_summary, normalized_content)
    if explicit_preview and normalized_content == normalized_preview:
        raise DevMindError("teaching_markdown must contain more detail than preview_summary")
    revision = metadata.get("content_revision", 0)
    if not isinstance(revision, int) or revision < 0:
        raise DevMindError("Knowledge content_revision must be a non-negative integer")
    if expected_revision is not None:
        if not isinstance(expected_revision, int) or expected_revision < 0:
            raise DevMindError("expected_revision must be a non-negative integer")
        if expected_revision != revision:
            raise DevMindError(
                f"stale Knowledge revision: expected {expected_revision}, current {revision}"
            )
    body = _ensure_preview_region(knowledge["body"])
    blocks = list(metadata.get("learning_blocks") or [])
    _validate_managed_regions(body, metadata, blocks)
    identifier = block_id or new_id("tb")
    if not isinstance(identifier, str) or not BLOCK_ID_PATTERN.fullmatch(identifier):
        raise DevMindError("block_id must start with 'tb_' and contain only letters or digits")
    block_index = next(
        (index for index, item in enumerate(blocks) if item.get("id") == identifier),
        None,
    )
    now = utc_now()
    if block_index is None:
        if _find_block(body, identifier) is not None:
            raise DevMindError(f"Knowledge body contains unregistered block {identifier}")
        rendered = _render_learning_block(identifier, normalized_content)
        body = _insert_block_under_heading(body, normalized_path, rendered)
        block = {
            "id": identifier,
            "created_by_session_id": learning_session_id,
            "last_updated_by_session_id": learning_session_id,
            "concept": concept or normalized_path[-1],
            "heading_path": normalized_path,
            "preview_summary": normalized_preview,
            "content_hash": _content_hash(normalized_content),
            "revision": 1,
            "source_refs": list(source_refs or []),
            "source_commit": source_commit,
            "created_at": now,
            "updated_at": now,
        }
        blocks.append(block)
        operation = "created"
    else:
        previous = dict(blocks[block_index])
        if list(previous.get("heading_path") or []) != normalized_path:
            raise DevMindError("an existing teaching block cannot change heading_path implicitly")
        if not isinstance(expected_content_hash, str) or not expected_content_hash:
            raise DevMindError("updating an existing teaching block requires expected_content_hash")
        if expected_content_hash != previous.get("content_hash"):
            raise DevMindError("stale teaching block content hash")
        located = _find_block(body, identifier)
        if located is None:
            raise DevMindError(f"tracked teaching block marker is missing: {identifier}")
        start, end, current_content = located
        if _content_hash(current_content) != previous.get("content_hash"):
            raise DevMindError(
                f"teaching block {identifier} was edited outside DevMind; merge it before updating"
            )
        rendered = _render_learning_block(identifier, normalized_content)
        body = body[:start] + rendered + body[end:]
        block = {
            **previous,
            "last_updated_by_session_id": learning_session_id,
            "concept": concept or previous.get("concept") or normalized_path[-1],
            "preview_summary": normalized_preview,
            "content_hash": _content_hash(normalized_content),
            "revision": int(previous.get("revision") or 0) + 1,
            "source_refs": list(source_refs or previous.get("source_refs") or []),
            "source_commit": source_commit or previous.get("source_commit"),
            "updated_at": now,
        }
        blocks[block_index] = block
        operation = "updated"
    body, preview_hash = _replace_managed_preview(body, blocks)
    metadata["learning_blocks"] = blocks
    metadata["content_revision"] = revision + 1
    metadata["managed_preview_hash"] = preview_hash
    metadata["updated_at"] = utc_now()
    path = root / knowledge["path"]
    write_markdown(path, metadata, body)
    upsert_registry(root, "knowledge", path)
    return {
        "id": knowledge_id,
        "path": knowledge["path"],
        "heading_path": normalized_path,
        "block": block,
        "operation": operation,
        "content_revision": metadata["content_revision"],
        "outline": _knowledge_outline(body),
        "metadata": metadata,
    }


def get_knowledge_outline(vault: str | Path, knowledge_id: str) -> dict[str, Any]:
    knowledge = get_knowledge(vault, knowledge_id)
    return {
        "id": knowledge_id,
        "name": knowledge["metadata"].get("name"),
        "path": knowledge["path"],
        "outline": _knowledge_outline(knowledge["body"]),
        "concept_progress": knowledge["metadata"].get("concept_progress") or [],
        "content_revision": knowledge["metadata"].get("content_revision", 0),
        "learning_blocks": knowledge["metadata"].get("learning_blocks") or [],
    }


def update_knowledge_concept_progress(
    vault: str | Path,
    knowledge_id: str,
    *,
    learning_session_id: str,
    coverage: dict[str, Any],
) -> dict[str, Any]:
    """Mirror auditable per-concept learning progress into the topic Knowledge file."""

    root = absolute_path(vault)
    knowledge = get_knowledge(root, knowledge_id)
    metadata = dict(knowledge["metadata"])
    if metadata.get("document_kind") != "learning_topic":
        return {"id": knowledge_id, "path": knowledge["path"], "metadata": metadata}
    if learning_session_id not in (metadata.get("learning_session_ids") or []):
        raise DevMindError(
            f"Learning Session {learning_session_id} is not attached to Knowledge {knowledge_id}"
        )
    concept = _required_string(coverage, "concept")
    progress = list(metadata.get("concept_progress") or [])
    index = next(
        (
            index
            for index, item in enumerate(progress)
            if item.get("learning_session_id") == learning_session_id
            and str(item.get("concept") or "").casefold() == concept.casefold()
        ),
        None,
    )
    entry = {
        "learning_session_id": learning_session_id,
        "concept": concept,
        "heading_path": list(coverage.get("heading_path") or []),
        "stage": coverage.get("stage"),
        "taught_summary": coverage.get("taught_summary"),
        "preview_summary": coverage.get("preview_summary"),
        "visible_teaching_verified": coverage.get("visible_teaching_verified") is True,
        "source_refs": list(coverage.get("source_refs") or []),
        "assessment": coverage.get("assessment"),
        "updated_at": coverage.get("updated_at") or utc_now(),
    }
    if index is None:
        progress.append(entry)
    else:
        progress[index] = entry
    metadata["concept_progress"] = progress
    metadata["updated_at"] = utc_now()
    path = root / knowledge["path"]
    write_markdown(path, metadata, knowledge["body"])
    upsert_registry(root, "knowledge", path)
    return {"id": knowledge_id, "path": knowledge["path"], "metadata": metadata}


def attach_evidence_to_knowledge(
    vault: str | Path, knowledge_id: str, evidence_id: str
) -> dict[str, Any]:
    root = absolute_path(vault)
    knowledge = get_knowledge(root, knowledge_id)
    evidence = get_evidence(root, evidence_id)["metadata"]
    if evidence.get("knowledge_id") != knowledge_id:
        raise DevMindError(f"Evidence {evidence_id} does not belong to Knowledge {knowledge_id}")
    metadata = dict(knowledge["metadata"])
    metadata["evidence_ids"] = _unique_strings(
        list(metadata.get("evidence_ids") or []) + [evidence_id], "evidence_ids"
    )
    metadata["updated_at"] = utc_now()
    path = root / knowledge["path"]
    write_markdown(path, metadata, knowledge["body"])
    upsert_registry(root, "knowledge", path)
    return {"id": knowledge_id, "path": knowledge["path"], "metadata": metadata}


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


def _knowledge_filename(value: str) -> str:
    """Produce a readable semantic filename; stable identity remains in frontmatter."""

    normalized = unicodedata.normalize("NFKC", value).strip()
    normalized = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", "-", normalized)
    normalized = re.sub(r"\s+", "", normalized)
    normalized = re.sub(r"-+", "-", normalized).strip("-. ")
    if not normalized:
        raise DevMindError("Knowledge name does not produce a usable filename")
    return f"{normalized[:96]}.md"


def _knowledge_case_ids(data: dict[str, Any]) -> list[str]:
    """Accept documented input aliases while storing the canonical learned_from field."""

    provided: list[tuple[str, list[Any]]] = []
    for field in ("learning_case_ids", "source_cases", "learned_from"):
        value = data.get(field)
        if value is not None:
            if not isinstance(value, list):
                raise DevMindError(
                    f"{field} must be a list; input learning_case_ids/source_cases/learned_from "
                    "all map to stored learned_from"
                )
            provided.append((field, value))
    if not provided:
        return []
    normalized = _unique_strings(provided[0][1], provided[0][0])
    for field, value in provided[1:]:
        candidate = _unique_strings(value, field)
        if candidate != normalized:
            raise DevMindError(
                "learning_case_ids, source_cases, and learned_from were all supplied but disagree"
            )
    return normalized


def _required_chinese_title(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DevMindError("Knowledge topic name must be a non-empty string")
    title = value.strip()
    if not re.search(r"[\u3400-\u9fff]", title):
        raise DevMindError("Knowledge topic name must contain a meaningful Chinese title")
    generic_titles = (
        r"第(?:[一二三四五六七八九十百]+|\d+)次(?:交互|对话)",
        r"用户(?:问题|提问|回答)",
        r"(?:AI|助手)\s*(?:回答|回复)",
        r"(?:知识点|章节)\s*(?:[一二三四五六七八九十百]+|\d+)?",
        r"(?i)(?:conversation|section|knowledge|topic)\s*\d*(?:学习|记录)?",
    )
    if any(re.fullmatch(pattern, title) for pattern in generic_titles):
        raise DevMindError("Knowledge topic name must describe the actual learning subject")
    return title


def _required_chinese_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DevMindError(f"{field} must be a non-empty string")
    text = value.strip()
    if not re.search(r"[\u3400-\u9fff]", text):
        raise DevMindError(f"{field} must contain a Chinese knowledge explanation")
    return text


def _validate_heading_path(value: Any) -> list[str]:
    if not isinstance(value, list) or not 1 <= len(value) <= 3:
        raise DevMindError("heading_path must contain 1-3 headings for Markdown levels 2-4")
    headings = [_required_chinese_title(item) for item in value]
    if PREVIEW_HEADING in headings:
        raise DevMindError("快速预览 is a managed section and cannot be used in heading_path")
    if len({item.casefold() for item in headings}) != len(headings):
        raise DevMindError("heading_path cannot repeat the same heading")
    return headings


def _preview_summary(value: Any, teaching_markdown: str) -> str:
    if value is None:
        candidates = []
        in_fence = False
        for line in teaching_markdown.splitlines():
            stripped = line.strip()
            if stripped.startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence or not stripped or stripped.startswith(("#", "<!--", "> 对应实现")):
                continue
            candidates.append(re.sub(r"^[-*]\s+", "", stripped))
            if candidates:
                break
        value = candidates[0] if candidates else teaching_markdown.strip()
    summary = _required_chinese_text(value, "preview_summary")
    summary = re.sub(r"\s+", " ", summary).strip()
    if len(summary) > 240:
        raise DevMindError("preview_summary cannot exceed 240 characters")
    if "```" in summary or summary.startswith("#"):
        raise DevMindError("preview_summary must be one concise knowledge conclusion")
    if re.match(r"^(?:已讲解|讲解了|已介绍|介绍了|说明了|本段)", summary):
        raise DevMindError("preview_summary must summarize knowledge, not the teaching process")
    return summary


def _content_hash(value: str) -> str:
    normalized = value.replace("\r\n", "\n").strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _ensure_preview_region(body: str) -> str:
    start_count = body.count(PREVIEW_START)
    end_count = body.count(PREVIEW_END)
    if start_count or end_count:
        if start_count != 1 or end_count != 1 or body.index(PREVIEW_START) > body.index(PREVIEW_END):
            raise DevMindError("Knowledge document has invalid managed preview markers")
        return body.rstrip() + "\n"

    lines = body.rstrip().splitlines()
    if not lines or not re.fullmatch(r"#\s+.+", lines[0]):
        raise DevMindError("learning-topic Knowledge body must start with one level-1 title")
    preview_heading = next(
        (index for index, line in enumerate(lines) if line.strip() == f"## {PREVIEW_HEADING}"),
        None,
    )
    marker_lines = ["", PREVIEW_START, PREVIEW_END, ""]
    if preview_heading is not None:
        lines[preview_heading + 1 : preview_heading + 1] = marker_lines
    else:
        insertion = next(
            (index for index, line in enumerate(lines[1:], start=1) if line.startswith("## ")),
            len(lines),
        )
        preview_lines = [f"## {PREVIEW_HEADING}", "", PREVIEW_START, PREVIEW_END, ""]
        if insertion and lines[insertion - 1].strip():
            preview_lines.insert(0, "")
        lines[insertion:insertion] = preview_lines
    return "\n".join(lines).rstrip() + "\n"


def _preview_content(body: str) -> str:
    pattern = re.compile(
        rf"(?ms)^{re.escape(PREVIEW_START)}[ \t]*\n(.*?)(?=^{re.escape(PREVIEW_END)}[ \t]*$)"
    )
    match = pattern.search(body)
    if not match:
        raise DevMindError("Knowledge document is missing the managed preview region")
    return match.group(1).strip()


def _replace_managed_preview(
    body: str, blocks: list[dict[str, Any]]
) -> tuple[str, str]:
    summaries: list[str] = []
    for block in blocks:
        summary = str(block.get("preview_summary") or "").strip()
        if summary and summary not in summaries:
            summaries.append(summary)
    content = "\n".join(f"- {summary}" for summary in summaries)
    pattern = re.compile(
        rf"(?ms)^{re.escape(PREVIEW_START)}[ \t]*\n.*?^{re.escape(PREVIEW_END)}[ \t]*$"
    )
    replacement = f"{PREVIEW_START}\n{content + chr(10) if content else ''}{PREVIEW_END}"
    updated, count = pattern.subn(replacement, body, count=1)
    if count != 1:
        raise DevMindError("Knowledge document is missing the managed preview region")
    return updated.rstrip() + "\n", _content_hash(content)


def _validate_managed_regions(
    body: str, metadata: dict[str, Any], blocks: list[dict[str, Any]]
) -> None:
    current_preview_hash = _content_hash(_preview_content(body))
    expected_preview_hash = metadata.get("managed_preview_hash")
    if expected_preview_hash is not None and current_preview_hash != expected_preview_hash:
        raise DevMindError(
            "the managed quick preview was edited outside DevMind; merge it before writing"
        )
    identifiers = [str(item.get("id") or "") for item in blocks]
    if len(identifiers) != len(set(identifiers)):
        raise DevMindError("Knowledge learning_blocks contains duplicate block IDs")
    body_identifiers = re.findall(
        r'^<!-- devmind:block:start id="([^"]+)" -->$', body, flags=re.MULTILINE
    )
    block_ranges = _managed_block_line_ranges(body)
    if len(block_ranges) != len(body_identifiers):
        raise DevMindError("Knowledge document has unmatched or nested teaching block markers")
    untracked = set(body_identifiers) - set(identifiers)
    if untracked:
        raise DevMindError(
            "Knowledge document contains untracked teaching blocks: " + ", ".join(sorted(untracked))
        )
    for block in blocks:
        identifier = str(block.get("id") or "")
        located = _find_block(body, identifier)
        if located is None:
            raise DevMindError(f"tracked teaching block marker is missing: {identifier}")
        if _content_hash(located[2]) != block.get("content_hash"):
            raise DevMindError(
                f"teaching block {identifier} was edited outside DevMind; merge it before writing"
            )


def _find_block(body: str, block_id: str) -> tuple[int, int, str] | None:
    pattern = re.compile(
        rf'(?ms)^<!-- devmind:block:start id="{re.escape(block_id)}" -->\s*\n(.*?)\n<!-- devmind:block:end -->'
    )
    matches = list(pattern.finditer(body))
    if len(matches) > 1:
        raise DevMindError(f"duplicate teaching block marker: {block_id}")
    if not matches:
        return None
    match = matches[0]
    return match.start(), match.end(), match.group(1).strip()


def _render_learning_block(block_id: str, content: str) -> str:
    if "<!-- devmind:" in content:
        raise DevMindError("teaching_markdown cannot contain DevMind control markers")
    return (
        f"{BLOCK_START_TEMPLATE.format(block_id=block_id)}\n\n"
        f"{content.strip()}\n\n"
        f"{BLOCK_END}"
    )


def _managed_block_line_ranges(body: str) -> list[tuple[int, int]]:
    """Return opaque line ranges for managed blocks.

    Markdown headings inside a teaching block are user-visible content, not
    document structure. Keeping these ranges opaque prevents a later
    checkpoint from inserting a new block inside an earlier block merely
    because the earlier explanation contained an H2/H3 heading.
    """

    lines = body.splitlines()
    ranges: list[tuple[int, int]] = []
    start: int | None = None
    for index, line in enumerate(lines):
        if re.fullmatch(r'<!-- devmind:block:start id="[^"\n]+" -->', line):
            if start is not None:
                raise DevMindError("Knowledge document has nested teaching block markers")
            start = index
        elif line.strip() == BLOCK_END:
            if start is None:
                raise DevMindError("Knowledge document has unmatched teaching block markers")
            ranges.append((start, index))
            start = None
    if start is not None:
        raise DevMindError("Knowledge document has unmatched teaching block markers")
    return ranges


def _insert_block_under_heading(
    body: str, heading_path: list[str], rendered_block: str
) -> str:
    lines = body.rstrip().splitlines()
    opaque_lines = {
        line_index
        for start, end in _managed_block_line_ranges(body)
        for line_index in range(start, end + 1)
    }
    if not lines or not re.fullmatch(r"#\s+.+", lines[0]):
        raise DevMindError("learning-topic Knowledge body must start with one level-1 title")
    region_start = 1
    region_end = len(lines)
    target_index = -1
    for offset, title in enumerate(heading_path):
        level = offset + 2
        pattern = re.compile(rf"^{'#' * level}\s+{re.escape(title)}\s*$")
        matches = [
            index
            for index in range(region_start, region_end)
            if index not in opaque_lines and pattern.fullmatch(lines[index])
        ]
        if len(matches) > 1:
            raise DevMindError(f"duplicate heading under the same parent: {title}")
        if matches:
            target_index = matches[0]
        else:
            insertion = region_end
            new_lines = ([""] if insertion and lines[insertion - 1].strip() else []) + [
                f"{'#' * level} {title}",
                "",
            ]
            lines[insertion:insertion] = new_lines
            target_index = insertion + (1 if new_lines[0] == "" else 0)
            region_end += len(new_lines)
            opaque_lines = {
                line_index
                for start, end in _managed_block_line_ranges("\n".join(lines))
                for line_index in range(start, end + 1)
            }
        child_start = target_index + 1
        child_end = len(lines)
        for index in range(child_start, len(lines)):
            if index in opaque_lines:
                continue
            match = re.match(r"^(#{1,6})\s+", lines[index])
            if match and len(match.group(1)) <= level:
                child_end = index
                break
        region_start, region_end = child_start, child_end

    direct_end = region_end
    for index in range(target_index + 1, region_end):
        if index in opaque_lines:
            continue
        match = re.match(r"^(#{1,6})\s+", lines[index])
        if match:
            direct_end = index
            break
    addition = ([""] if direct_end and lines[direct_end - 1].strip() else []) + [
        *rendered_block.splitlines(),
        "",
    ]
    lines[direct_end:direct_end] = addition
    return "\n".join(lines).rstrip() + "\n"


def _upsert_outline_content(body: str, heading_path: list[str], content: str) -> str:
    lines = body.rstrip().splitlines()
    if not lines or not re.fullmatch(r"#\s+.+", lines[0]):
        raise DevMindError("learning-topic Knowledge body must start with one level-1 title")
    region_start = 1
    region_end = len(lines)
    target_index = -1
    for offset, title in enumerate(heading_path):
        level = offset + 2
        pattern = re.compile(rf"^{'#' * level}\s+{re.escape(title)}\s*$")
        matches = [
            index
            for index in range(region_start, region_end)
            if pattern.fullmatch(lines[index])
        ]
        if len(matches) > 1:
            raise DevMindError(f"duplicate heading under the same parent: {title}")
        if matches:
            target_index = matches[0]
        else:
            insertion = region_end
            new_lines = ([""] if insertion and lines[insertion - 1].strip() else []) + [
                f"{'#' * level} {title}",
                "",
            ]
            lines[insertion:insertion] = new_lines
            target_index = insertion + (1 if new_lines[0] == "" else 0)
            region_end += len(new_lines)
        child_start = target_index + 1
        child_end = len(lines)
        for index in range(child_start, len(lines)):
            match = re.match(r"^(#{1,6})\s+", lines[index])
            if match and len(match.group(1)) <= level:
                child_end = index
                break
        region_start, region_end = child_start, child_end

    direct_end = region_end
    for index in range(target_index + 1, region_end):
        if re.match(r"^#{1,6}\s+", lines[index]):
            direct_end = index
            break
    replacement = ["", *content.splitlines(), ""]
    lines[target_index + 1 : direct_end] = replacement
    return "\n".join(lines).rstrip() + "\n"


def _knowledge_outline(body: str) -> list[dict[str, Any]]:
    outline: list[dict[str, Any]] = []
    stack: list[str] = []
    opaque_lines = {
        line_index
        for start, end in _managed_block_line_ranges(body)
        for line_index in range(start, end + 1)
    }
    for line_index, line in enumerate(body.splitlines()):
        if line_index in opaque_lines:
            continue
        match = re.match(r"^(#{1,4})\s+(.+?)\s*$", line)
        if not match:
            continue
        level = len(match.group(1))
        title = match.group(2)
        if level == 1:
            stack = [title]
        else:
            stack = stack[: level - 1]
            stack.append(title)
        outline.append({"level": level, "title": title, "path": list(stack)})
    return outline


def _validate_prefixed_id(value: Any, prefix: str, field: str) -> str:
    if not isinstance(value, str) or not value.startswith(prefix):
        raise DevMindError(f"{field} must start with {prefix!r}")
    return value


def _link_knowledge_to_case(
    root: Path, case_id: str, knowledge_id: str, path: Path, name: str
) -> None:
    case = get_case(root, case_id)
    knowledge_ids = list(case["metadata"].get("knowledge_ids") or [])
    if knowledge_id in knowledge_ids:
        return
    learned = _section_content(case["body"], "Knowledge Learned")
    knowledge_link = f"- [[{path.stem}|{name}]]"
    updated_learned = "\n".join(part for part in (learned.rstrip(), knowledge_link) if part)
    update_case(
        root,
        case_id,
        {
            "knowledge_ids": [*knowledge_ids, knowledge_id],
            "sections": {"Knowledge Learned": updated_learned},
        },
    )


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
