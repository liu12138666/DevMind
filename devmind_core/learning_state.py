"""Auditable incremental state for teaching, source exposure, and assessment."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .assets import get_case, get_evidence, get_knowledge
from .errors import DevMindError
from .project import get_project, resolve_project
from .session import get_session, update_session
from .util import absolute_path, utc_now


CONCEPT_STAGES = ("introduced", "explained", "practiced", "verified")
ASSESSMENT_RESULTS = ("unassessed", "incorrect", "insufficient", "partial", "correct")
QUESTION_KINDS = ("comprehension", "application", "transfer", "pretest", "exploration")
SOURCE_EXPOSURE_LEVELS = (
    "agent_inspected",
    "explained_only",
    "excerpt_shown",
    "user_navigated",
    "user_explained",
    "user_modified",
)


def record_coverage(vault: str | Path, session_id: str, data: dict[str, Any]) -> dict[str, Any]:
    root = absolute_path(vault)
    session = get_session(root, session_id)
    concept = _required_string(data, "concept")
    stage = data.get("stage", "introduced")
    if stage not in CONCEPT_STAGES:
        raise DevMindError(f"invalid concept stage: {stage!r}")
    knowledge_id = data.get("knowledge_id")
    if knowledge_id is not None:
        if not isinstance(knowledge_id, str) or not knowledge_id.startswith("kn_"):
            raise DevMindError("knowledge_id must start with 'kn_'")
        knowledge = get_knowledge(root, knowledge_id)
        if session["learning_case_id"] not in knowledge["metadata"].get("learned_from", []):
            raise DevMindError(
                f"Knowledge {knowledge_id} is not linked to Case {session['learning_case_id']}"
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
    item = {
        **(previous or {}),
        "concept": concept,
        "knowledge_id": knowledge_id or (previous or {}).get("knowledge_id"),
        "stage": stage,
        "taught_summary": taught_summary or (previous or {}).get("taught_summary"),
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
    if index is None:
        ledger.append(item)
    else:
        ledger[index] = item
    updated = update_session(root, session_id, {"coverage_ledger": ledger})
    return {"coverage": item, "session": updated}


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
    session = get_session(vault, session_id)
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
    required_stage = "practiced" if kind == "transfer" else "explained"
    missing: list[dict[str, str]] = []
    for concept in concepts:
        index = _find_concept(session["coverage_ledger"], concept, None)
        item = session["coverage_ledger"][index] if index is not None else None
        if item is None or CONCEPT_STAGES.index(item.get("stage", "introduced")) < CONCEPT_STAGES.index(
            required_stage
        ):
            missing.append(
                {
                    "concept": concept,
                    "required_stage": required_stage,
                    "actual_stage": item.get("stage", "not_introduced") if item else "not_introduced",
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
    kind = _required_string(data, "kind")
    if kind not in {"comprehension", "application", "transfer"}:
        raise DevMindError("assessment kind must be comprehension, application, or transfer")
    gate = check_question(root, session_id, {"kind": kind, "concepts": [concept]})
    if not gate["allowed"]:
        raise DevMindError(f"question prerequisite is not satisfied: {gate['missing']}")
    verdict = _required_string(data, "verdict")
    if verdict not in ASSESSMENT_RESULTS or verdict == "unassessed":
        raise DevMindError("assessment verdict must be incorrect, insufficient, partial, or correct")
    basis = _required_string(data, "basis")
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
    assessment = {
        "kind": kind,
        "result": verdict,
        "basis": basis,
        "user_response": _required_string(data, "user_response"),
        "claim_checks": checked_claims,
        "evidence_ids": evidence_ids,
        "assessed_at": utc_now(),
    }
    index = _find_concept(session["coverage_ledger"], concept, None)
    if index is None:
        raise DevMindError(f"concept is not in the coverage ledger: {concept}")
    ledger = list(session["coverage_ledger"])
    item = dict(ledger[index])
    item["assessment"] = assessment
    if verdict == "correct":
        target = {"comprehension": "explained", "application": "practiced", "transfer": "verified"}[kind]
        if CONCEPT_STAGES.index(target) > CONCEPT_STAGES.index(item["stage"]):
            item["stage"] = target
    item["updated_at"] = utc_now()
    ledger[index] = item
    updated = update_session(root, session_id, {"coverage_ledger": ledger})
    return {
        "assessment": assessment,
        "coverage": item,
        "evidence_ready": verdict in {"partial", "correct"},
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
        "evidence_ids": sorted(set(evidence_ids)),
        "misconceptions": session["misconceptions"],
        "pending_items": session["pending_items"],
        "next_action": next_action,
    }


def _find_concept(items: list[dict[str, Any]], concept: str, knowledge_id: str | None) -> int | None:
    for index, item in enumerate(items):
        if knowledge_id and item.get("knowledge_id") == knowledge_id:
            return index
        if str(item.get("concept") or "").casefold() == concept.casefold():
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
