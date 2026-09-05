"""Auditable incremental state for teaching, source exposure, and assessment."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .assets import (
    attach_evidence_to_knowledge,
    create_or_attach_session_knowledge,
    get_case,
    get_evidence,
    get_knowledge,
    get_knowledge_outline,
    record_evidence,
    update_knowledge_concept_progress,
    upsert_knowledge_section,
    update_case,
)
from .errors import DevMindError
from .project import get_project, resolve_project
from .session import get_session, update_session
from .util import absolute_path, utc_now


CONCEPT_STAGES = ("introduced", "explained", "practiced", "verified")
ASSESSMENT_RESULTS = ("unassessed", "incorrect", "insufficient", "partial", "correct")
QUESTION_KINDS = ("comprehension", "application", "transfer", "pretest", "exploration")
QUESTION_CONTEXT_MODES = (
    "no_code",
    "inline_excerpt",
    "inline_pseudocode",
    "prior_display",
    "navigation_practice",
)
QUESTION_TRANSFORMATIONS = (
    "condition_change",
    "boundary_analysis",
    "debugging",
    "change_impact",
    "near_transfer",
    "comparison",
)
KNOWLEDGE_TARGET_KINDS = ("session_topic", "related_gap", "independent_topic")
RELATED_KNOWLEDGE_HEADING = "相关知识补充"


SOURCE_EXPOSURE_LEVELS = (
    "agent_inspected",
    "explained_only",
    "excerpt_shown",
    "user_navigated",
    "user_explained",
    "user_modified",
)


def record_coverage(
    vault: str | Path,
    session_id: str,
    data: dict[str, Any],
    *,
    _visible_teaching_verified: bool = False,
) -> dict[str, Any]:
    root = absolute_path(vault)
    session = get_session(root, session_id)
    concept = _required_string(data, "concept")
    stage = data.get("stage", "introduced")
    if stage not in CONCEPT_STAGES:
        raise DevMindError(f"invalid concept stage: {stage!r}")
    knowledge_id = data.get("knowledge_id") or session.get("knowledge_document_id")
    if knowledge_id is not None:
        if not isinstance(knowledge_id, str) or not knowledge_id.startswith("kn_"):
            raise DevMindError("knowledge_id must start with 'kn_'")
        knowledge = get_knowledge(root, knowledge_id)
        if session["learning_case_id"] not in knowledge["metadata"].get("learned_from", []):
            raise DevMindError(
                f"Knowledge {knowledge_id} is not linked to Case {session['learning_case_id']}"
            )
        if session.get("knowledge_document_id") and knowledge_id != session["knowledge_document_id"]:
            if knowledge["metadata"].get("document_kind") != "learning_topic":
                raise DevMindError(
                    "additional Session Knowledge targets must be learning_topic documents"
                )
            if session_id not in (knowledge["metadata"].get("learning_session_ids") or []):
                raise DevMindError(
                    f"Learning Session {session_id} is not attached to Knowledge {knowledge_id}"
                )
    taught_summary = data.get("taught_summary")
    if CONCEPT_STAGES.index(stage) >= CONCEPT_STAGES.index("explained"):
        taught_summary = _required_string(data, "taught_summary")
    elif taught_summary is not None and not isinstance(taught_summary, str):
        raise DevMindError("taught_summary must be a string")

    ledger = list(session["coverage_ledger"])
    index = _find_concept(ledger, concept, knowledge_id)
    now = utc_now()
    previous = ledger[index] if index is not None else None
    if previous is not None:
        previous_stage = previous.get("stage", "introduced")
        if CONCEPT_STAGES.index(stage) < CONCEPT_STAGES.index(previous_stage):
            raise DevMindError(f"concept stage cannot regress: {previous_stage} → {stage}")
        previous_knowledge = previous.get("knowledge_id")
        if previous_knowledge and knowledge_id and previous_knowledge != knowledge_id:
            raise DevMindError("a coverage item cannot be relinked to another Knowledge node")

    assessment = data.get("assessment", (previous or {}).get("assessment"))
    if assessment is not None:
        _validate_assessment_summary(assessment)
        assessment = dict(assessment)
        assessment["evidence_ids"] = _string_list(
            assessment.get("evidence_ids", []), "assessment.evidence_ids"
        )
        for evidence_id in assessment["evidence_ids"]:
            evidence = get_evidence(root, evidence_id)["metadata"]
            if evidence.get("learning_case_id") != session["learning_case_id"]:
                raise DevMindError(f"Evidence {evidence_id} does not belong to this Learning Case")
    knowledge_target_kind = data.get(
        "knowledge_target_kind", (previous or {}).get("knowledge_target_kind", "session_topic")
    )
    if knowledge_target_kind not in KNOWLEDGE_TARGET_KINDS:
        raise DevMindError(f"invalid knowledge target kind: {knowledge_target_kind!r}")
    item = {
        **(previous or {}),
        "concept": concept,
        "knowledge_id": knowledge_id or (previous or {}).get("knowledge_id"),
        "knowledge_target_kind": knowledge_target_kind,
        "stage": stage,
        "taught_summary": taught_summary or (previous or {}).get("taught_summary"),
        "preview_summary": data.get(
            "preview_summary", (previous or {}).get("preview_summary")
        ),
        "heading_path": data.get("heading_path", (previous or {}).get("heading_path", [])),
        "prerequisite_concepts": _string_list(
            data.get("prerequisite_concepts", (previous or {}).get("prerequisite_concepts", [])),
            "prerequisite_concepts",
        ),
        "source_refs": _source_refs(
            root,
            session["project_source_id"],
            data.get("source_refs", (previous or {}).get("source_refs", [])),
        ),
        "assessment": assessment,
        "introduced_at": (previous or {}).get("introduced_at", now),
        "updated_at": now,
    }
    incoming_block_ids = _string_list(data.get("block_ids", []), "block_ids")
    item["block_ids"] = list(
        dict.fromkeys([*((previous or {}).get("block_ids") or []), *incoming_block_ids])
    )
    item["visible_teaching_verified"] = bool(
        (previous or {}).get("visible_teaching_verified") or _visible_teaching_verified
    )
    if index is None:
        ledger.append(item)
    else:
        ledger[index] = item
    session_updates: dict[str, Any] = {"coverage_ledger": ledger}
    progress_knowledge_id = None
    if item.get("knowledge_id"):
        knowledge = get_knowledge(root, item["knowledge_id"])
        if (
            knowledge["metadata"].get("document_kind") == "learning_topic"
            and session_id in (knowledge["metadata"].get("learning_session_ids") or [])
        ):
            progress_knowledge_id = item["knowledge_id"]
            attached_ids = list(session.get("knowledge_document_ids") or [])
            if item["knowledge_id"] not in attached_ids:
                attached_ids.append(item["knowledge_id"])
                session_updates["knowledge_document_ids"] = attached_ids
    updated = update_session(root, session_id, session_updates)
    if progress_knowledge_id:
        update_knowledge_concept_progress(
            root,
            progress_knowledge_id,
            learning_session_id=session_id,
            coverage=item,
        )
    return {"coverage": item, "session": updated}


def record_learning_checkpoint(
    vault: str | Path, session_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    """Persist one teaching checkpoint with a single Agent command."""

    root = absolute_path(vault)
    session = get_session(root, session_id)
    knowledge_target_kind = _checkpoint_target_kind(data.get("knowledge_target"))
    heading_path = _checkpoint_heading_path(
        data.get("heading_path"), knowledge_target_kind
    )
    stage = data.get("stage", "explained")
    if stage not in CONCEPT_STAGES:
        raise DevMindError(f"invalid concept stage: {stage!r}")
    concept = data.get("concept")
    if concept is None and isinstance(heading_path, list) and heading_path:
        concept = heading_path[-1]
    concept = _required_string({"concept": concept}, "concept")
    teaching_markdown = _required_string(data, "teaching_markdown")
    # The Core cannot inspect the Claude UI directly. Requiring an explicit,
    # byte-for-byte echo still makes the delivery boundary auditable and avoids
    # silently treating an intended draft as content that the user already saw.
    visible_teaching_markdown = _required_string(data, "visible_teaching_markdown")
    if visible_teaching_markdown != teaching_markdown:
        raise DevMindError(
            "teaching_markdown must exactly match visible_teaching_markdown; "
            "do not persist or assess hidden teaching content"
        )
    preview_summary = _required_string(data, "preview_summary")
    taught_summary = str(data.get("taught_summary") or preview_summary).strip()
    if stage in {"explained", "practiced", "verified"} and not taught_summary:
        raise DevMindError("taught_summary or preview_summary is required")
    expected_revision = data.get("expected_revision")
    if not isinstance(expected_revision, int) or expected_revision < 0:
        raise DevMindError("learning checkpoint requires a non-negative expected_revision")
    if "assessment" in data:
        _validate_assessment_summary(data["assessment"])
    validated_source_refs = _source_refs(
        root, session["project_source_id"], data.get("source_refs", [])
    )
    source_exposure = data.get("source_exposure", [])
    if not isinstance(source_exposure, list) or any(
        not isinstance(item, dict) for item in source_exposure
    ):
        raise DevMindError("source_exposure must be a list of objects")
    for exposure in source_exposure:
        if exposure.get("level") == "excerpt_shown":
            relative_path = _required_string(exposure, "relative_path")
            if "```" not in teaching_markdown or relative_path not in teaching_markdown:
                raise DevMindError(
                    "excerpt_shown requires teaching_markdown to contain the displayed code fence "
                    "and its relative path"
                )
    source_commit = get_case(root, session["learning_case_id"])["metadata"].get(
        "source_commit"
    )
    # Resolve/create a secondary topic only after all payload validation above
    # succeeds, so malformed checkpoints do not leave orphan Knowledge files.
    knowledge_id, knowledge_target_kind = _resolve_checkpoint_knowledge(
        root, session_id, session, data.get("knowledge_target")
    )
    section = upsert_knowledge_section(
        root,
        knowledge_id,
        learning_session_id=session_id,
        heading_path=heading_path,
        teaching_markdown=teaching_markdown,
        preview_summary=preview_summary,
        block_id=data.get("block_id"),
        concept=concept,
        expected_revision=expected_revision,
        expected_content_hash=data.get("expected_content_hash"),
        source_refs=validated_source_refs,
        source_commit=source_commit,
    )
    coverage = record_coverage(
        root,
        session_id,
        {
            "concept": concept,
            "knowledge_id": knowledge_id,
            "knowledge_target_kind": knowledge_target_kind,
            "stage": stage,
            "heading_path": heading_path,
            "taught_summary": taught_summary,
            "preview_summary": preview_summary,
            "block_ids": [section["block"]["id"]],
            "prerequisite_concepts": data.get("prerequisite_concepts", []),
            "source_refs": validated_source_refs,
            **({"assessment": data["assessment"]} if "assessment" in data else {}),
        },
        _visible_teaching_verified=True,
    )
    exposures = []
    for exposure in source_exposure:
        exposures.append(record_source_exposure(root, session_id, exposure)["source_exposure"])
    checkpoint = {
        "kind": "teaching",
        "knowledge_id": knowledge_id,
        "knowledge_target_kind": knowledge_target_kind,
        "concept": concept,
        "heading_path": heading_path,
        "stage": stage,
        "block_id": section["block"]["id"],
        "content_revision": section["content_revision"],
        "recorded_at": utc_now(),
    }
    knowledge_document_ids = list(session.get("knowledge_document_ids") or [])
    if session.get("knowledge_document_id") and session["knowledge_document_id"] not in knowledge_document_ids:
        knowledge_document_ids.insert(0, session["knowledge_document_id"])
    if knowledge_id not in knowledge_document_ids:
        knowledge_document_ids.append(knowledge_id)
    updated = update_session(
        root,
        session_id,
        {"knowledge_document_ids": knowledge_document_ids, "last_checkpoint": checkpoint},
    )
    return {
        "knowledge_section": section,
        "coverage": coverage["coverage"],
        "source_exposure": exposures,
        "session": updated,
    }



def _checkpoint_target_kind(target: Any) -> str:
    if target is None:
        return "session_topic"
    if not isinstance(target, dict):
        raise DevMindError("knowledge_target must be an object")
    kind = target.get("kind", "session_topic")
    if kind not in KNOWLEDGE_TARGET_KINDS:
        raise DevMindError(f"invalid knowledge target kind: {kind!r}")
    return kind


def _resolve_checkpoint_knowledge(
    root: Path,
    session_id: str,
    session: dict[str, Any],
    target: Any,
) -> tuple[str, str]:
    """Resolve the document for a checkpoint without conflating topic depth.

    The primary Session topic remains the default target. Small prerequisite or
    clarification gaps stay in that document under a dedicated H2. A systematic
    topic is attached as a peer learning-topic document, reusing an exact
    name/alias match before a new document is created.
    """

    kind = _checkpoint_target_kind(target)
    target = target or {"kind": kind}
    primary_id = session.get("knowledge_document_id")
    if kind in {"session_topic", "related_gap"}:
        if not primary_id:
            raise DevMindError(
                "legacy Learning Session has no primary Knowledge document; "
                "attach one before recording checkpoints"
            )
        return primary_id, kind

    target_id = target.get("knowledge_id")
    existing = get_knowledge(root, target_id) if target_id else None
    if existing and existing["metadata"].get("document_kind") != "learning_topic":
        raise DevMindError("independent_topic must target a learning_topic Knowledge document")
    if existing:
        name = str(existing["metadata"].get("name") or "").strip()
        category = str(existing["metadata"].get("category") or "engineering")
    else:
        name = _required_string(target, "name")
        primary = get_knowledge(root, primary_id) if primary_id else None
        category = str(
            target.get("category")
            or ((primary or {}).get("metadata") or {}).get("category")
            or "engineering"
        )
    aliases = target.get("aliases", [])
    if not isinstance(aliases, list) or any(
        not isinstance(alias, str) or not alias.strip() for alias in aliases
    ):
        raise DevMindError("knowledge_target.aliases must be a list of non-empty strings")
    document = create_or_attach_session_knowledge(
        root,
        learning_session_id=session_id,
        learning_case_id=session["learning_case_id"],
        name=name,
        category=category,
        aliases=aliases,
        knowledge_id=target_id,
    )
    return document["id"], kind


def _checkpoint_heading_path(value: Any, target_kind: str) -> list[str]:
    if not isinstance(value, list) or not value or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise DevMindError("heading_path must be a non-empty list of semantic headings")
    path = [item.strip() for item in value]
    if target_kind == "related_gap" and path[0] != RELATED_KNOWLEDGE_HEADING:
        path.insert(0, RELATED_KNOWLEDGE_HEADING)
    if target_kind == "related_gap" and len(path) < 2:
        raise DevMindError(
            f"related_gap must place a knowledge point below {RELATED_KNOWLEDGE_HEADING!r}"
        )
    return path

def migrate_legacy_session_knowledge(
    vault: str | Path, session_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    """Merge a legacy multi-node Session into one semantic topic document without deletion."""

    root = absolute_path(vault)
    session = get_session(root, session_id)
    if session.get("knowledge_document_id"):
        raise DevMindError(
            f"Learning Session already uses Knowledge {session['knowledge_document_id']}"
        )
    sections = data.get("sections")
    if not isinstance(sections, list) or not sections:
        raise DevMindError(
            "legacy migration requires sections with concept, heading_path, and Chinese content"
        )
    coverage_by_concept = {
        str(item.get("concept") or "").casefold(): item for item in session["coverage_ledger"]
    }
    section_by_concept: dict[str, dict[str, Any]] = {}
    for section in sections:
        if not isinstance(section, dict):
            raise DevMindError("each migration section must be an object")
        concept = _required_string(section, "concept")
        key = concept.casefold()
        if key not in coverage_by_concept:
            raise DevMindError(f"migration section is not present in coverage: {concept}")
        if key in section_by_concept:
            raise DevMindError(f"duplicate migration section for concept: {concept}")
        if not isinstance(section.get("heading_path"), list):
            raise DevMindError(f"migration section {concept!r} requires heading_path")
        _required_string(section, "content")
        section_by_concept[key] = section
    missing = [
        item["concept"]
        for key, item in coverage_by_concept.items()
        if key not in section_by_concept
    ]
    if missing:
        raise DevMindError(
            "migration must place every covered concept in the hierarchy: " + ", ".join(missing)
        )

    document = create_or_attach_session_knowledge(
        root,
        learning_session_id=session_id,
        learning_case_id=session["learning_case_id"],
        name=_required_string(data, "name"),
        category=str(data.get("category") or "engineering"),
        aliases=data.get("aliases") or [],
    )
    updated_coverage = []
    document_revision = int(document["metadata"].get("content_revision") or 0)
    for item in session["coverage_ledger"]:
        section = section_by_concept[item["concept"].casefold()]
        saved_section = upsert_knowledge_section(
            root,
            document["id"],
            learning_session_id=session_id,
            heading_path=section["heading_path"],
            teaching_markdown=section["content"],
            preview_summary=section.get("preview_summary"),
            concept=item["concept"],
            expected_revision=document_revision,
            source_refs=list(item.get("source_refs") or []),
            source_commit=get_case(root, session["learning_case_id"])["metadata"].get(
                "source_commit"
            ),
        )
        document_revision = saved_section["content_revision"]
        updated_coverage.append(
            {
                **item,
                "knowledge_id": document["id"],
                "heading_path": section["heading_path"],
                "preview_summary": saved_section["block"]["preview_summary"],
                "block_ids": [saved_section["block"]["id"]],
                "updated_at": utc_now(),
            }
        )
    legacy_ids = sorted(
        {
            item.get("knowledge_id")
            for item in session["coverage_ledger"]
            if item.get("knowledge_id") and item.get("knowledge_id") != document["id"]
        }
    )
    document_path = Path(document["path"])
    updated_case = update_case(
        root,
        session["learning_case_id"],
        {
            "knowledge_ids": [document["id"]],
            "sections": {
                "Knowledge Learned": f"- [[{document_path.stem}|{document['metadata']['name']}]]"
            },
        },
    )
    checkpoint = {
        "kind": "knowledge_migration",
        "knowledge_document_id": document["id"],
        "legacy_knowledge_ids": legacy_ids,
        "recorded_at": utc_now(),
    }
    updated_session = update_session(
        root,
        session_id,
        {
            "knowledge_document_id": document["id"],
            "knowledge_document_ids": [document["id"]],
            "coverage_ledger": updated_coverage,
            "last_checkpoint": checkpoint,
        },
    )
    for item in updated_coverage:
        update_knowledge_concept_progress(
            root,
            document["id"],
            learning_session_id=session_id,
            coverage=item,
        )
    return {
        "knowledge_document": get_knowledge_outline(root, document["id"]),
        "legacy_knowledge_ids_preserved": legacy_ids,
        "case": updated_case,
        "session": updated_session,
    }


def record_source_exposure(
    vault: str | Path, session_id: str, data: dict[str, Any]
) -> dict[str, Any]:
    root = absolute_path(vault)
    session = get_session(root, session_id)
    relative_path = _required_string(data, "relative_path")
    level = _required_string(data, "level")
    if level not in SOURCE_EXPOSURE_LEVELS:
        raise DevMindError(f"invalid source exposure level: {level!r}")
    _validate_relative_source(root, session["project_source_id"], relative_path)
    line_count = data.get("line_count")
    if line_count is not None and (not isinstance(line_count, int) or line_count < 1):
        raise DevMindError("line_count must be a positive integer")
    if level == "excerpt_shown" and line_count is None:
        raise DevMindError("excerpt_shown requires line_count")
    if line_count is not None and line_count > 100:
        raise DevMindError("a displayed code excerpt cannot exceed 100 lines")

    symbol = data.get("symbol")
    if symbol is not None and not isinstance(symbol, str):
        raise DevMindError("symbol must be a string")
    entries = list(session["source_exposure"])
    index = next(
        (
            i
            for i, item in enumerate(entries)
            if item.get("relative_path") == relative_path and item.get("symbol") == symbol
        ),
        None,
    )
    previous = entries[index] if index is not None else None
    if previous and SOURCE_EXPOSURE_LEVELS.index(level) < SOURCE_EXPOSURE_LEVELS.index(
        previous["level"]
    ):
        raise DevMindError(f"source exposure cannot regress: {previous['level']} → {level}")
    entry = {
        **(previous or {}),
        "relative_path": relative_path,
        "symbol": symbol,
        "level": level,
        "line_count": line_count,
        "purpose": data.get("purpose") or (previous or {}).get("purpose"),
        "updated_at": utc_now(),
    }
    if index is None:
        entries.append(entry)
    else:
        entries[index] = entry
    updated = update_session(root, session_id, {"source_exposure": entries})
    return {"source_exposure": entry, "session": updated}


def check_question(vault: str | Path, session_id: str, data: dict[str, Any]) -> dict[str, Any]:
    root = absolute_path(vault)
    session = get_session(root, session_id)
    kind = _required_string(data, "kind")
    if kind not in QUESTION_KINDS:
        raise DevMindError(f"invalid question kind: {kind!r}")
    concepts = _string_list(data.get("concepts"), "concepts")
    if not concepts:
        raise DevMindError("concepts must not be empty")
    if kind in {"pretest", "exploration"}:
        return {
            "allowed": True,
            "kind": kind,
            "negative_evidence_allowed": False,
            "reason": "未教学知识只能作为前测或探索，回答错误不得形成负向能力 Evidence。",
            "missing": [],
        }
    question = _required_string(data, "question")
    transformation = _required_string(data, "transformation")
    if transformation not in QUESTION_TRANSFORMATIONS:
        raise DevMindError(
            "formal questions require a transformation: "
            + ", ".join(QUESTION_TRANSFORMATIONS)
        )
    novel_context = _required_string(data, "novel_context")
    expected_reasoning = _string_list(data.get("expected_reasoning"), "expected_reasoning")
    if not expected_reasoning:
        raise DevMindError("expected_reasoning must contain at least one reasoning step")
    context_mode = _required_string(data, "context_mode")
    if context_mode not in QUESTION_CONTEXT_MODES:
        raise DevMindError(f"invalid question context_mode: {context_mode!r}")
    requires_navigation = data.get("requires_user_navigation", False)
    if not isinstance(requires_navigation, bool):
        raise DevMindError("requires_user_navigation must be a boolean")
    navigation_language = re.search(
        r"(?:请|需要|先)?(?:打开|查找|前往|进入).{0,24}(?:文件|目录|路径|代码)", question
    )
    if context_mode == "navigation_practice":
        if kind not in {"application", "transfer"} or data.get("user_opted_in") is not True:
            raise DevMindError(
                "navigation_practice requires an explicit user opt-in and an application/transfer task"
            )
        requires_navigation = True
    elif requires_navigation or navigation_language:
        raise DevMindError(
            "formal questions must be self-contained unless the user opted into navigation_practice"
        )
    source_refs = _source_refs(root, session["project_source_id"], data.get("source_refs", []))
    if context_mode in {"inline_excerpt", "inline_pseudocode", "prior_display"} and not source_refs:
        raise DevMindError(f"{context_mode} requires source_refs")
    visible_context = data.get("visible_context")
    if context_mode in {"inline_excerpt", "inline_pseudocode"}:
        if not isinstance(visible_context, str) or not visible_context.strip():
            raise DevMindError(f"{context_mode} requires visible_context shown with the question")
    if context_mode in {"inline_excerpt", "prior_display"}:
        missing_exposure = []
        for ref in source_refs:
            exposure = next(
                (
                    item
                    for item in session["source_exposure"]
                    if item.get("relative_path") == ref["relative_path"]
                    and (
                        not ref.get("symbol")
                        or not item.get("symbol")
                        or item.get("symbol") == ref.get("symbol")
                    )
                ),
                None,
            )
            if exposure is None or SOURCE_EXPOSURE_LEVELS.index(exposure["level"]) < SOURCE_EXPOSURE_LEVELS.index(
                "excerpt_shown"
            ):
                missing_exposure.append(ref)
        if missing_exposure:
            raise DevMindError(
                f"{context_mode} requires code that was actually shown to the user: {missing_exposure}"
            )
    prerequisite = _question_prerequisites(session, kind, concepts)
    return {
        **prerequisite,
        "question": question,
        "transformation": transformation,
        "novel_context": novel_context,
        "expected_reasoning": expected_reasoning,
        "context_mode": context_mode,
        "requires_user_navigation": requires_navigation,
        "source_refs": source_refs,
    }


def _question_prerequisites(
    session: dict[str, Any], kind: str, concepts: list[str]
) -> dict[str, Any]:
    required_stage = "practiced" if kind == "transfer" else "explained"
    missing: list[dict[str, Any]] = []
    for concept in concepts:
        index = _find_concept(session["coverage_ledger"], concept, None)
        item = session["coverage_ledger"][index] if index is not None else None
        actual_stage = item.get("stage", "not_introduced") if item else "not_introduced"
        stage_satisfied = item is not None and CONCEPT_STAGES.index(actual_stage) >= CONCEPT_STAGES.index(
            required_stage
        )
        teaching_block_ids = list(item.get("block_ids") or []) if item else []
        visible_teaching_verified = bool(
            item and item.get("visible_teaching_verified") is True
        )
        if not stage_satisfied or not teaching_block_ids or not visible_teaching_verified:
            missing.append(
                {
                    "concept": concept,
                    "required_stage": required_stage,
                    "actual_stage": actual_stage,
                    "teaching_checkpoint_recorded": bool(teaching_block_ids),
                    "visible_teaching_verified": visible_teaching_verified,
                    "reason": (
                        "stage_not_satisfied"
                        if not stage_satisfied
                        else "missing_visible_teaching_checkpoint"
                    ),
                }
            )
    return {
        "allowed": not missing,
        "kind": kind,
        "negative_evidence_allowed": True,
        "required_stage": required_stage,
        "missing": missing,
    }


def record_assessment(vault: str | Path, session_id: str, data: dict[str, Any]) -> dict[str, Any]:
    root = absolute_path(vault)
    session = get_session(root, session_id)
    concept = _required_string(data, "concept")
    kind = data.get("kind")
    if not isinstance(kind, str) or not kind.strip():
        raise DevMindError(
            "assessment kind is required; expected payload fields: concept, kind, verdict, "
            "basis, user_response, claim_checks. kind must be comprehension, application, "
            "or transfer"
        )
    kind = kind.strip()
    if kind not in {"comprehension", "application", "transfer"}:
        raise DevMindError("assessment kind must be comprehension, application, or transfer")
    gate = _question_prerequisites(session, kind, [concept])
    if not gate["allowed"]:
        raise DevMindError(f"question prerequisite is not satisfied: {gate['missing']}")
    verdict = _required_string(data, "verdict")
    if verdict not in ASSESSMENT_RESULTS or verdict == "unassessed":
        raise DevMindError("assessment verdict must be incorrect, insufficient, partial, or correct")
    basis = _required_string(data, "basis")
    user_response = _required_string(data, "user_response")
    claim_checks = data.get("claim_checks")
    if not isinstance(claim_checks, list) or not claim_checks:
        raise DevMindError("claim_checks must be a non-empty list")
    checked_claims = []
    supported = False
    for claim in claim_checks:
        if not isinstance(claim, dict):
            raise DevMindError("each claim check must be an object")
        claim_verdict = _required_string(claim, "verdict")
        if claim_verdict not in {"incorrect", "insufficient", "partial", "correct"}:
            raise DevMindError(f"invalid claim verdict: {claim_verdict!r}")
        refs = _source_refs(root, session["project_source_id"], claim.get("source_refs", []))
        if refs:
            supported = True
        checked_claims.append(
            {
                "claim": _required_string(claim, "claim"),
                "verdict": claim_verdict,
                "basis": _required_string(claim, "basis"),
                "source_refs": refs,
            }
        )
    if verdict in {"partial", "correct"} and not supported:
        raise DevMindError("partial/correct assessment requires at least one verified source reference")
    evidence_ids = _string_list(data.get("evidence_ids", []), "evidence_ids")
    for evidence_id in evidence_ids:
        evidence = get_evidence(root, evidence_id)["metadata"]
        if evidence.get("learning_case_id") != session["learning_case_id"]:
            raise DevMindError(f"Evidence {evidence_id} does not belong to this Learning Case")
    index = _find_concept(session["coverage_ledger"], concept, None)
    if index is None:
        raise DevMindError(f"concept is not in the coverage ledger: {concept}")
    ledger = list(session["coverage_ledger"])
    item = dict(ledger[index])
    knowledge_id = item.get("knowledge_id") or session.get("knowledge_document_id")
    if not knowledge_id:
        raise DevMindError("assessment concept is not linked to a Knowledge document")
    for evidence_id in evidence_ids:
        evidence = get_evidence(root, evidence_id)["metadata"]
        if evidence.get("knowledge_id") != knowledge_id:
            raise DevMindError(f"Evidence {evidence_id} does not belong to Knowledge {knowledge_id}")
    for evidence_id in evidence_ids:
        attach_evidence_to_knowledge(root, knowledge_id, evidence_id)
    if data.get("create_evidence", True) and not evidence_ids:
        source = next(
            (
                ref
                for claim in checked_claims
                for ref in claim.get("source_refs", [])
            ),
            {},
        )
        evidence_type = {
            "comprehension": "explanation",
            "application": "practice",
            "transfer": "transfer",
        }[kind]
        signal = {
            "correct": "positive",
            "partial": "uncertainty",
            "insufficient": "uncertainty",
            "incorrect": "negative",
        }[verdict]
        created = record_evidence(
            root,
            {
                "knowledge_id": knowledge_id,
                "candidate_concept": concept,
                "learning_case_id": session["learning_case_id"],
                "project_source_id": session["project_source_id"],
                "type": evidence_type,
                "signal": signal,
                "attribution": "user",
                "source": source,
                "context": f"对“{concept}”进行{kind}验证",
                "user_demonstration": f"用户回答：{user_response}",
                "agent_assessment": f"判定为{_assessment_label(verdict)}：{basis}",
                "verification": _assessment_verification(checked_claims),
            },
        )
        evidence_ids.append(created["id"])
        attach_evidence_to_knowledge(root, knowledge_id, created["id"])
    assessment = {
        "kind": kind,
        "result": verdict,
        "basis": basis,
        "user_response": user_response,
        "claim_checks": checked_claims,
        "evidence_ids": evidence_ids,
        "assessed_at": utc_now(),
    }
    item["assessment"] = assessment
    if verdict == "correct":
        target = {"comprehension": "explained", "application": "practiced", "transfer": "verified"}[kind]
        if CONCEPT_STAGES.index(target) > CONCEPT_STAGES.index(item["stage"]):
            item["stage"] = target
    item["updated_at"] = utc_now()
    ledger[index] = item
    updated = update_session(root, session_id, {"coverage_ledger": ledger})
    knowledge = get_knowledge(root, knowledge_id)
    if (
        knowledge["metadata"].get("document_kind") == "learning_topic"
        and session_id in (knowledge["metadata"].get("learning_session_ids") or [])
    ):
        update_knowledge_concept_progress(
            root,
            knowledge_id,
            learning_session_id=session_id,
            coverage=item,
        )
    return {
        "assessment": assessment,
        "coverage": item,
        "evidence_ids": evidence_ids,
        "evidence_recorded": bool(evidence_ids),
        "session": updated,
    }


def audit_session_integrity(vault: str | Path, session_id: str) -> dict[str, Any]:
    root = absolute_path(vault)
    session = get_session(root, session_id)
    errors: list[str] = []
    warnings: list[str] = []
    try:
        case = get_case(root, session["learning_case_id"])
    except DevMindError as exc:
        errors.append(str(exc))
        case = None
    try:
        project = get_project(root, session["project_source_id"])
    except DevMindError as exc:
        errors.append(str(exc))
        project = None
    if case and case["metadata"].get("project_source_id") != session["project_source_id"]:
        errors.append("Learning Session Project Source does not match its Learning Case")
    knowledge_document_id = session.get("knowledge_document_id")
    knowledge_document_ids = list(session.get("knowledge_document_ids") or [])
    if knowledge_document_id and knowledge_document_id not in knowledge_document_ids:
        knowledge_document_ids.insert(0, knowledge_document_id)
    for attached_id in knowledge_document_ids:
        try:
            document = get_knowledge(root, attached_id)
            if document["metadata"].get("document_kind") != "learning_topic":
                errors.append(f"Session Knowledge document {attached_id} is not a learning_topic document")
            if session_id not in (document["metadata"].get("learning_session_ids") or []):
                errors.append(f"Session Knowledge document {attached_id} does not link back to the Learning Session")
        except DevMindError as exc:
            errors.append(str(exc))
    for item in session["coverage_ledger"]:
        knowledge_id = item.get("knowledge_id")
        if knowledge_id:
            try:
                get_knowledge(root, knowledge_id)
            except DevMindError as exc:
                errors.append(str(exc))
        for evidence_id in (item.get("assessment") or {}).get("evidence_ids", []):
            try:
                get_evidence(root, evidence_id)
            except DevMindError as exc:
                errors.append(str(exc))
    source_drift = None
    if case and project and Path(project["path"]).is_dir():
        resolved = resolve_project(project["path"], root)
        expected = case["metadata"].get("source_commit")
        current = resolved.get("current_commit")
        if expected and current and expected != current:
            source_drift = {"case_commit": expected, "current_commit": current}
            warnings.append("Project source commit has changed since the Learning Case started")
    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "source_drift": source_drift,
    }


def resume_context(vault: str | Path, session_id: str) -> dict[str, Any]:
    root = absolute_path(vault)
    session = get_session(root, session_id)
    integrity = audit_session_integrity(root, session_id)
    if not integrity["valid"]:
        return {"resume_allowed": False, "integrity": integrity, "session": session}
    case = get_case(root, session["learning_case_id"])
    knowledge_states = []
    evidence_ids: list[str] = []
    for item in session["coverage_ledger"]:
        knowledge_id = item.get("knowledge_id")
        if knowledge_id:
            knowledge = get_knowledge(root, knowledge_id)["metadata"]
            knowledge_states.append(
                {
                    "id": knowledge_id,
                    "name": knowledge.get("name"),
                    "state": knowledge.get("state"),
                    "confidence": knowledge.get("confidence"),
                }
            )
        evidence_ids.extend((item.get("assessment") or {}).get("evidence_ids", []))
    next_action = session.get("current_step") or session.get("current_stage")
    knowledge_document = None
    if session.get("knowledge_document_id"):
        knowledge_document = get_knowledge_outline(root, session["knowledge_document_id"])
    knowledge_documents = [
        get_knowledge_outline(root, knowledge_id)
        for knowledge_id in (session.get("knowledge_document_ids") or [])
        if knowledge_id != session.get("knowledge_document_id")
    ]
    return {
        "resume_allowed": True,
        "integrity": integrity,
        "case": {
            "id": session["learning_case_id"],
            "name": case["metadata"].get("name"),
            "status": case["metadata"].get("status"),
            "source_commit": case["metadata"].get("source_commit"),
        },
        "checkpoint": {
            "stage": session.get("current_stage"),
            "step": session.get("current_step"),
            "last_checkpoint": session.get("last_checkpoint"),
        },
        "coverage_ledger": session["coverage_ledger"],
        "source_exposure": session["source_exposure"],
        "knowledge_states": knowledge_states,
        "knowledge_document": knowledge_document,
        "knowledge_documents": knowledge_documents,
        "evidence_ids": sorted(set(evidence_ids)),
        "misconceptions": session["misconceptions"],
        "pending_items": session["pending_items"],
        "next_action": next_action,
    }


def _find_concept(items: list[dict[str, Any]], concept: str, knowledge_id: str | None) -> int | None:
    for index, item in enumerate(items):
        if str(item.get("concept") or "").casefold() != concept.casefold():
            continue
        if knowledge_id is None or item.get("knowledge_id") == knowledge_id:
            return index
    return None


def _validate_assessment_summary(value: Any) -> None:
    if not isinstance(value, dict):
        raise DevMindError("assessment must be an object")
    result = value.get("result")
    if result not in ASSESSMENT_RESULTS:
        raise DevMindError(f"invalid assessment result: {result!r}")
    if result != "unassessed" and not isinstance(value.get("basis"), str):
        raise DevMindError("assessed coverage requires a basis")


def _source_refs(root: Path, project_id: str, value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        raise DevMindError("source_refs must be a list")
    refs: list[dict[str, str]] = []
    for ref in value:
        if not isinstance(ref, dict):
            raise DevMindError("each source reference must be an object")
        relative = _required_string(ref, "relative_path")
        _validate_relative_source(root, project_id, relative)
        item = {"relative_path": relative}
        if ref.get("symbol") is not None:
            item["symbol"] = _required_string(ref, "symbol")
        refs.append(item)
    return refs


def _validate_relative_source(root: Path, project_id: str, relative: str) -> None:
    project = get_project(root, project_id)
    project_root = Path(project["path"]).resolve()
    target = (project_root / relative).resolve()
    try:
        target.relative_to(project_root)
    except ValueError as exc:
        raise DevMindError(f"source path escapes Project Source: {relative}") from exc
    if not target.is_file():
        raise DevMindError(f"source path does not exist in Project Source: {relative}")


def _required_string(data: dict[str, Any], field: str) -> str:
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise DevMindError(f"{field} must be a non-empty string")
    return value.strip()


def _string_list(value: Any, field: str) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise DevMindError(f"{field} must be a list of non-empty strings")
    return list(dict.fromkeys(item.strip() for item in value))


def _assessment_label(value: str) -> str:
    return {
        "correct": "正确",
        "partial": "部分正确",
        "insufficient": "信息不足",
        "incorrect": "错误",
    }[value]


def _assessment_verification(claims: list[dict[str, Any]]) -> str:
    lines = []
    for claim in claims:
        refs = "、".join(ref["relative_path"] for ref in claim.get("source_refs", []))
        suffix = f"；来源：{refs}" if refs else ""
        lines.append(
            f"{claim['claim']}：{_assessment_label(claim['verdict'])}，{claim['basis']}{suffix}"
        )
    return "\n".join(lines)
    create_or_attach_session_knowledge,
