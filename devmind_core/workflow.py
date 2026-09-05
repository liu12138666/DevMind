"""Deterministic transitions used by the semantic learning Skills."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from .analysis import read_project_index
from .assets import (
    _section_content,
    create_case,
    create_or_attach_session_knowledge,
    get_case,
    get_evidence,
    get_knowledge,
    get_knowledge_outline,
    update_case,
)
from .errors import DevMindError
from .ids import new_id
from .project import get_project, update_project
from .session import create_session, get_session, list_sessions, update_session


def start_learning_case(
    vault: str | Path,
    project_source_id: str,
    feature_id: str,
    *,
    claude_session_id: str | None = None,
    transcript_path: str | None = None,
    knowledge_title: str | None = None,
    knowledge_category: str | None = None,
    knowledge_subject: str | None = None,
    knowledge_document_id: str | None = None,
) -> dict[str, Any]:
    project = get_project(vault, project_source_id)
    active = list_sessions(vault, project_source_id=project_source_id, status="active")
    if active:
        raise DevMindError(
            f"Project Source already has active Learning Session {active[0]['id']}; "
            "resume or pause it before starting another Case"
        )
    subject = _knowledge_subject(project, knowledge_subject)
    if knowledge_subject and project.get("knowledge_subject") != subject:
        project = update_project(vault, project_source_id, {"knowledge_subject": subject})
    topic_category = knowledge_category or f"engineering/{_category_segment(subject)}"
    index = read_project_index(vault, project_source_id)
    feature = next(
        (item for item in index["feature_inventory"] if item.get("id") == feature_id),
        None,
    )
    if feature is None:
        raise DevMindError(f"Feature is not present in the current Project Index: {feature_id}")
    if feature.get("status") != "verified":
        raise DevMindError(
            f"Feature {feature_id} is {feature.get('status')}; obtain implementation evidence first"
        )
    paths = [item["relative_path"] for item in feature["evidence"]]
    case = create_case(
        vault,
        {
            "name": feature["name"],
            "project_source_id": project_source_id,
            "source_commit": index.get("analyzed_commit"),
            "scope": {"original": [feature_id], "expanded": []},
            "feature_evidence": paths,
            "sections": {
                "Goal": feature.get("goal") or feature["name"],
                "Low-resolution Map": feature.get("flow_summary") or "待追踪",
                "Important Files / Symbols": "\n".join(f"- `{path}`" for path in paths),
            },
        },
    )
    claude_sessions = []
    if claude_session_id:
        claude_sessions.append(
            {
                "session_id": claude_session_id,
                "transcript_path": transcript_path,
                "started_at": case["metadata"]["created_at"],
                "ended_at": None,
                "reason": None,
            }
        )
    session_id = new_id("ls")
    if knowledge_document_id:
        existing_knowledge = get_knowledge(vault, knowledge_document_id)
        topic_title = knowledge_title or str(existing_knowledge["metadata"]["name"])
    else:
        topic_title = knowledge_title or f"{feature['name']}学习"
    knowledge_document = create_or_attach_session_knowledge(
        vault,
        learning_session_id=session_id,
        learning_case_id=case["id"],
        name=topic_title,
        category=topic_category,
        knowledge_id=knowledge_document_id,
    )
    refreshed_case = get_case(vault, case["id"])
    case = {"id": case["id"], **refreshed_case}
    session = create_session(
        vault,
        {
            "id": session_id,
            "learning_case_id": case["id"],
            "project_source_id": project_source_id,
            "knowledge_document_id": knowledge_document["id"],
            "knowledge_document_ids": [knowledge_document["id"]],
            "status": "active",
            "current_stage": "initial_probe",
            "current_step": feature.get("flow_summary"),
            "claude_sessions": claude_sessions,
        },
    )
    return {
        "project": project,
        "feature": feature,
        "case": case,
        "session": session,
        "knowledge_document": knowledge_document,
    }


def _knowledge_subject(project: dict[str, Any], explicit: str | None) -> str:
    value = explicit or project.get("knowledge_subject") or project.get("display_name")
    if not isinstance(value, str) or not value.strip():
        value = Path(str(project["path"])).name
    subject = unicodedata.normalize("NFKC", value).strip()
    if not subject:
        raise DevMindError("Project Source does not provide a usable Knowledge subject")
    return subject


def _category_segment(value: str) -> str:
    segment = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", "-", value)
    segment = re.sub(r"\s+", " ", segment).strip("-. ")
    if not segment or segment in {".", ".."}:
        raise DevMindError("Knowledge subject does not produce a usable category directory")
    return segment[:80]


def complete_learning_case(
    vault: str | Path,
    session_id: str,
    *,
    reconstruction: str,
    practice: str,
    open_gaps: str = "",
    practice_skipped_reason: str | None = None,
) -> dict[str, Any]:
    if not reconstruction.strip():
        raise DevMindError("Feature Reconstruction is required before Case completion")
    if not practice.strip() and not (practice_skipped_reason or "").strip():
        raise DevMindError("Practice result or an explicit skip reason is required")
    session = get_session(vault, session_id)
    case_before = get_case(vault, session["learning_case_id"])
    coverage = session["coverage_ledger"]
    if not coverage:
        raise DevMindError("Learning coverage must be recorded before Case completion")
    coverage_knowledge_ids: list[str] = []
    session_knowledge_id = session.get("knowledge_document_id")
    for item in coverage:
        concept = str(item.get("concept") or "<unknown>")
        knowledge_id = item.get("knowledge_id")
        if not isinstance(knowledge_id, str):
            raise DevMindError(f"Coverage concept {concept!r} is not linked to a Knowledge node")
        knowledge = get_knowledge(vault, knowledge_id)
        if session["learning_case_id"] not in knowledge["metadata"].get("learned_from", []):
            raise DevMindError(f"Knowledge {knowledge_id} is not linked to this Learning Case")
        session_knowledge_ids = set(session.get("knowledge_document_ids") or [])
        if session_knowledge_id:
            session_knowledge_ids.add(session_knowledge_id)
        if session_knowledge_ids and knowledge_id not in session_knowledge_ids:
            raise DevMindError(
                f"Coverage concept {concept!r} uses Knowledge {knowledge_id}, which is not "
                "attached to this Learning Session"
            )
        if knowledge["metadata"].get("document_kind") == "learning_topic":
            outline = get_knowledge_outline(vault, knowledge_id)["outline"]
            if not any(item["level"] >= 2 for item in outline) or not re.search(
                r"(?m)^(?!#)\S", knowledge["body"]
            ):
                raise DevMindError(f"Knowledge {knowledge_id} has no hierarchical learning content")
            heading_path = item.get("heading_path")
            outline_paths = {
                tuple(entry["path"][1:]) for entry in outline if entry.get("level", 0) >= 2
            }
            if not isinstance(heading_path, list) or tuple(heading_path) not in outline_paths:
                raise DevMindError(
                    f"Coverage concept {concept!r} has no valid semantic heading path"
                )
        elif not _section_content(knowledge["body"], "Core Knowledge"):
            raise DevMindError(f"Knowledge {knowledge_id} has no recorded Core Knowledge")
        coverage_knowledge_ids.append(knowledge_id)
        if item.get("stage") not in {"explained", "practiced", "verified"}:
            raise DevMindError(f"Coverage concept {concept!r} was introduced but not explained")
        if not str(item.get("taught_summary") or "").strip():
            raise DevMindError(f"Coverage concept {concept!r} has no taught summary")
        assessment = item.get("assessment")
        if not isinstance(assessment, dict) or not str(assessment.get("basis") or "").strip():
            raise DevMindError(f"Coverage concept {concept!r} has no explicit mastery assessment")
        if assessment.get("result") == "unassessed" and concept.casefold() not in open_gaps.casefold():
            raise DevMindError(
                f"Unassessed concept {concept!r} must be explicitly listed in Open Gaps"
            )

    case_knowledge_ids = set(case_before["metadata"].get("knowledge_ids") or [])
    missing_links = set(coverage_knowledge_ids) - case_knowledge_ids
    if missing_links:
        raise DevMindError(f"Learning Case is missing Knowledge links: {', '.join(sorted(missing_links))}")
    evidence = _case_evidence(vault, session["learning_case_id"])
    if not evidence and not (practice_skipped_reason or "").strip():
        raise DevMindError("Case completion requires Evidence or an explicit practice skip reason")
    coverage_summary = _coverage_summary(coverage)
    practice_summary = practice.strip()
    if practice_skipped_reason:
        practice_summary = "未进行实践：" + practice_skipped_reason.strip()
    case = update_case(
        vault,
        session["learning_case_id"],
        {
            "status": "completed",
            "sections": {
                "My Reconstruction": reconstruction,
                "Practice": practice_summary,
                "Open Gaps": open_gaps,
                "Learning Coverage": coverage_summary,
            },
        },
    )
    completed = update_session(
        vault,
        session_id,
        {
            "status": "completed",
            "current_stage": "completed",
            "current_step": None,
            "last_checkpoint": {
                "kind": "completion",
                "coverage_count": len(coverage),
                "evidence_count": len(evidence),
            },
        },
    )
    return {"case": case, "session": completed}


def _case_evidence(vault: str | Path, case_id: str) -> list[dict[str, Any]]:
    registry_path = Path(vault).resolve() / ".devmind/evidence-registry.json"
    try:
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DevMindError(f"cannot read Evidence registry {registry_path}: {exc}") from exc
    results = []
    for evidence_id, entry in registry.get("items", {}).items():
        if entry.get("learning_case_id") == case_id:
            results.append(get_evidence(vault, evidence_id)["metadata"])
    return results


def _coverage_summary(coverage: list[dict[str, Any]]) -> str:
    stage_labels = {
        "introduced": "已引入",
        "explained": "已讲解",
        "practiced": "已练习",
        "verified": "已验证",
    }
    result_labels = {
        "unassessed": "未评估",
        "incorrect": "错误",
        "insufficient": "信息不足",
        "partial": "部分正确",
        "correct": "正确",
    }
    blocks = []
    for item in coverage:
        assessment = item.get("assessment") or {}
        blocks.append(
            "\n".join(
                (
                    f"### {item['concept']}",
                    f"- 学习阶段：{stage_labels.get(item.get('stage'), item.get('stage'))}",
                    f"- 已讲内容：{item.get('taught_summary')}",
                    f"- 掌握判断：{result_labels.get(assessment.get('result'), assessment.get('result'))}",
                    f"- 判断依据：{assessment.get('basis')}",
                    f"- Knowledge：`{item.get('knowledge_id')}`",
                )
            )
        )
    return "\n\n".join(blocks)
