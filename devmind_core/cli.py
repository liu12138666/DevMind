"""Command-line adapter for deterministic DevMind operations."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Sequence

from .analysis import analyze_project, read_project_index, write_project_index
from .assets import (
    consolidate_knowledge,
    create_case,
    find_knowledge,
    get_case,
    get_evidence,
    get_knowledge,
    get_knowledge_outline,
    query_knowledge,
    record_evidence,
    update_case,
    upsert_knowledge_section,
)
from .config import CONFIG_DIR_ENV, get_config, set_vault
from .errors import DevMindError
from .hooks import session_end as hook_session_end
from .hooks import session_start as hook_session_start
from .ids import PREFIXES, new_id
from .learning_state import (
    check_question,
    migrate_legacy_session_knowledge,
    record_assessment,
    record_coverage,
    record_learning_checkpoint,
    record_source_exposure,
    resume_context,
)
from .project import (
    list_projects,
    rebuild_project_registry,
    register_project,
    resolve_and_register,
    resolve_project,
)
from .registry import rebuild_all, rebuild_registry, upsert_registry
from .session import (
    active_for_cwd,
    create_session,
    get_session,
    list_sessions,
    pause_session,
    resume_session,
    update_session,
)
from .structure import sync_structure
from .vault import initialize_vault
from .validation import require_valid_vault, validate_vault
from .workflow import complete_learning_case, start_learning_case


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="devmind", description="Deterministic core for DevMind")
    parser.add_argument(
        "--config-dir",
        help=f"override ~/.devmind (also available as {CONFIG_DIR_ENV})",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    config = subparsers.add_parser("config", help="read or update global configuration")
    config_commands = config.add_subparsers(dest="config_command", required=True)
    config_commands.add_parser("get")
    set_vault_parser = config_commands.add_parser("set-vault")
    set_vault_parser.add_argument("path")
    set_vault_parser.add_argument("--obsidian", action="store_true")

    vault = subparsers.add_parser("vault", help="initialize or adopt a Vault")
    vault_commands = vault.add_subparsers(dest="vault_command", required=True)
    for action in ("init", "adopt"):
        action_parser = vault_commands.add_parser(action)
        action_parser.add_argument("path")

    structure = subparsers.add_parser("structure", help="maintain knowledge structure")
    structure_commands = structure.add_subparsers(dest="structure_command", required=True)
    structure_sync = structure_commands.add_parser("sync")
    structure_sync.add_argument("--vault")

    identifier = subparsers.add_parser("id", help="generate stable IDs")
    id_commands = identifier.add_subparsers(dest="id_command", required=True)
    id_new = id_commands.add_parser("new")
    id_new.add_argument("type", choices=tuple(PREFIXES))

    registry = subparsers.add_parser("registry", help="maintain rebuildable registries")
    registry_commands = registry.add_subparsers(dest="registry_command", required=True)
    upsert = registry_commands.add_parser("upsert")
    upsert.add_argument("type", choices=("knowledge", "case", "evidence"))
    upsert.add_argument("file")
    upsert.add_argument("--vault")
    rebuild = registry_commands.add_parser("rebuild")
    rebuild.add_argument("type", choices=("all", "knowledge", "case", "evidence"))
    rebuild.add_argument("--vault")

    project = subparsers.add_parser("project", help="resolve and register Project Sources")
    project_commands = project.add_subparsers(dest="project_command", required=True)
    project_resolve = project_commands.add_parser("resolve")
    project_resolve.add_argument("--cwd", required=True)
    project_resolve.add_argument("--register", action="store_true")
    project_resolve.add_argument("--vault")
    project_register = project_commands.add_parser("register")
    project_register.add_argument("--json", required=True)
    project_register.add_argument("--vault")
    project_list = project_commands.add_parser("list")
    project_list.add_argument("--vault")
    project_analyze = project_commands.add_parser("analyze")
    project_analyze.add_argument("id")
    project_analyze.add_argument("--max-files", type=int, default=5000)
    project_analyze.add_argument("--force", action="store_true")
    project_analyze.add_argument("--vault")
    project_index = project_commands.add_parser("index")
    project_index.add_argument("id")
    project_index.add_argument("--vault")
    project_index_write = project_commands.add_parser("write-index")
    project_index_write.add_argument("id")
    project_index_write.add_argument("--json", required=True)
    project_index_write.add_argument("--vault")
    project_rebuild = project_commands.add_parser("rebuild-registry")
    project_rebuild.add_argument("--vault")

    session = subparsers.add_parser("session", help="maintain Learning Session runtime state")
    session_commands = session.add_subparsers(dest="session_command", required=True)
    session_create = session_commands.add_parser("create")
    session_create.add_argument("--json", required=True)
    session_create.add_argument("--vault")
    session_update = session_commands.add_parser("update")
    session_update.add_argument("id")
    session_update.add_argument("--json", required=True)
    session_update.add_argument("--vault")
    session_get = session_commands.add_parser("get")
    session_get.add_argument("id")
    session_get.add_argument("--vault")
    session_list = session_commands.add_parser("list")
    session_list.add_argument("--project-source-id")
    session_list.add_argument("--status", choices=("active", "paused", "completed", "abandoned"))
    session_list.add_argument("--vault")
    session_active = session_commands.add_parser("active")
    session_active.add_argument("--cwd", required=True)
    session_active.add_argument("--vault")
    for action in ("pause", "resume"):
        action_parser = session_commands.add_parser(action)
        action_parser.add_argument("id")
        action_parser.add_argument("--claude-session-id")
        action_parser.add_argument("--transcript-path")
        if action == "pause":
            action_parser.add_argument("--reason")
        action_parser.add_argument("--vault")

    hook = subparsers.add_parser("hook", help="handle Claude Code lifecycle events")
    hook_commands = hook.add_subparsers(dest="hook_command", required=True)
    hook_commands.add_parser("session-start")
    hook_commands.add_parser("session-end")

    case = subparsers.add_parser("case", help="create and update canonical Learning Cases")
    case_commands = case.add_subparsers(dest="case_command", required=True)
    case_create = case_commands.add_parser("create")
    case_create.add_argument("--json", required=True)
    case_create.add_argument("--vault")
    case_update = case_commands.add_parser("update")
    case_update.add_argument("id")
    case_update.add_argument("--json", required=True)
    case_update.add_argument("--vault")
    case_get = case_commands.add_parser("get")
    case_get.add_argument("id")
    case_get.add_argument("--vault")

    evidence = subparsers.add_parser("evidence", help="append immutable canonical Evidence")
    evidence_commands = evidence.add_subparsers(dest="evidence_command", required=True)
    evidence_record = evidence_commands.add_parser("record")
    evidence_record.add_argument("--json", required=True)
    evidence_record.add_argument("--vault")
    evidence_get = evidence_commands.add_parser("get")
    evidence_get.add_argument("id")
    evidence_get.add_argument("--vault")

    knowledge = subparsers.add_parser("knowledge", help="consolidate and query Knowledge Nodes")
    knowledge_commands = knowledge.add_subparsers(dest="knowledge_command", required=True)
    knowledge_consolidate = knowledge_commands.add_parser("consolidate")
    knowledge_consolidate.add_argument("--json", required=True)
    knowledge_consolidate.add_argument("--vault")
    knowledge_get = knowledge_commands.add_parser("get")
    knowledge_get.add_argument("id")
    knowledge_get.add_argument("--vault")
    knowledge_find = knowledge_commands.add_parser("find")
    knowledge_find.add_argument("name")
    knowledge_find.add_argument("--vault")
    knowledge_query = knowledge_commands.add_parser("query")
    knowledge_query.add_argument("query", nargs="?")
    knowledge_query.add_argument("--vault")
    knowledge_outline = knowledge_commands.add_parser("outline")
    knowledge_outline.add_argument("id")
    knowledge_outline.add_argument("--vault")
    knowledge_section = knowledge_commands.add_parser("section-upsert")
    knowledge_section.add_argument("id")
    knowledge_section.add_argument("--learning-session-id", required=True)
    knowledge_section.add_argument("--json", required=True)
    knowledge_section.add_argument("--vault")

    learning = subparsers.add_parser("learning", help="transition the learning workflow")
    learning_commands = learning.add_subparsers(dest="learning_command", required=True)
    learning_start = learning_commands.add_parser("start")
    learning_start.add_argument("--project-source-id", required=True)
    learning_start.add_argument("--feature-id", required=True)
    learning_start.add_argument("--claude-session-id")
    learning_start.add_argument("--transcript-path")
    learning_start.add_argument("--knowledge-title")
    learning_start.add_argument("--knowledge-category")
    learning_start.add_argument("--knowledge-subject")
    learning_start.add_argument("--knowledge-document-id")
    learning_start.add_argument("--vault")
    learning_complete = learning_commands.add_parser("complete")
    learning_complete.add_argument("session_id")
    learning_complete.add_argument("--json", required=True)
    learning_complete.add_argument("--vault")
    learning_coverage = learning_commands.add_parser(
        "coverage", help="incrementally record taught knowledge and learning state"
    )
    learning_coverage.add_argument("session_id")
    learning_coverage.add_argument("--json", required=True)
    learning_coverage.add_argument("--vault")
    learning_exposure = learning_commands.add_parser(
        "source-exposure", help="record what source code the user actually encountered"
    )
    learning_exposure.add_argument("session_id")
    learning_exposure.add_argument("--json", required=True)
    learning_exposure.add_argument("--vault")
    learning_question = learning_commands.add_parser(
        "question-check",
        help="validate taught prerequisites, self-contained context, and reasoning transformation",
    )
    learning_question.add_argument("session_id")
    learning_question.add_argument("--json", required=True)
    learning_question.add_argument("--vault")
    learning_assess = learning_commands.add_parser(
        "assess", help="record a source-backed assessment of a user answer"
    )
    learning_assess.add_argument("session_id")
    learning_assess.add_argument("--json", required=True)
    learning_assess.add_argument("--vault")
    learning_resume_context = learning_commands.add_parser(
        "resume-context", help="hydrate the full auditable state for a resumed session"
    )
    learning_resume_context.add_argument("session_id")
    learning_resume_context.add_argument("--vault")
    learning_checkpoint = learning_commands.add_parser(
        "checkpoint", help="persist a teaching section and its coverage state with one command"
    )
    learning_checkpoint.add_argument("session_id")
    learning_checkpoint.add_argument("--json", required=True)
    learning_checkpoint.add_argument("--vault")
    learning_migrate = learning_commands.add_parser(
        "migrate-knowledge", help="merge a legacy Session into one topic Knowledge document"
    )
    learning_migrate.add_argument("session_id")
    learning_migrate.add_argument("--json", required=True)
    learning_migrate.add_argument("--vault")

    schema = subparsers.add_parser("schema", help="validate canonical and runtime Vault data")
    schema_commands = schema.add_subparsers(dest="schema_command", required=True)
    schema_validate = schema_commands.add_parser("validate")
    schema_validate.add_argument("--vault")
    schema_validate.add_argument("--strict", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    arguments = list(argv if argv is not None else sys.argv[1:])
    try:
        override, arguments = _extract_config_dir(arguments)
    except DevMindError as exc:
        print(f"devmind: {exc}", file=sys.stderr)
        return 2
    args = parser.parse_args(arguments)
    if override or args.config_dir:
        os.environ[CONFIG_DIR_ENV] = override or args.config_dir
    try:
        result = dispatch(args)
    except DevMindError as exc:
        print(f"devmind: {exc}", file=sys.stderr)
        return 2
    if result is not None:
        if isinstance(result, str):
            print(result)
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def dispatch(args: argparse.Namespace) -> Any:
    if args.command == "config":
        if args.config_command == "get":
            config = get_config(required=False)
            return {"configured": True, **config.to_dict()} if config else {"configured": False}
        return set_vault(args.path, obsidian=args.obsidian).to_dict()

    if args.command == "vault":
        plugin_root = Path(__file__).resolve().parent.parent
        return initialize_vault(
            args.path,
            adopt=args.vault_command == "adopt",
            forbidden_root=plugin_root,
        )

    if args.command == "structure":
        vault = _vault_path(args.vault)
        return {"path": str(sync_structure(vault))}

    if args.command == "id":
        return new_id(args.type)

    if args.command == "registry":
        vault = _vault_path(args.vault)
        if args.registry_command == "upsert":
            return upsert_registry(vault, args.type, args.file)
        if args.type == "all":
            return rebuild_all(vault)
        return rebuild_registry(vault, args.type)

    if args.command == "project":
        vault = _vault_path(args.vault)
        if args.project_command == "resolve":
            return (
                resolve_and_register(args.cwd, vault)
                if args.register
                else resolve_project(args.cwd, vault)
            )
        if args.project_command == "register":
            return register_project(vault, _read_json_file(args.json))
        if args.project_command == "list":
            return list_projects(vault)
        if args.project_command == "analyze":
            if args.max_files < 1:
                raise DevMindError("--max-files must be positive")
            return analyze_project(vault, args.id, max_files=args.max_files, force=args.force)
        if args.project_command == "index":
            return read_project_index(vault, args.id)
        if args.project_command == "write-index":
            return write_project_index(vault, args.id, _read_json_file(args.json))
        return rebuild_project_registry(vault)

    if args.command == "session":
        vault = _vault_path(args.vault)
        if args.session_command == "create":
            return create_session(vault, _read_json_file(args.json))
        if args.session_command == "update":
            return update_session(vault, args.id, _read_json_file(args.json))
        if args.session_command == "get":
            return get_session(vault, args.id)
        if args.session_command == "list":
            return list_sessions(
                vault,
                project_source_id=args.project_source_id,
                status=args.status,
            )
        if args.session_command == "active":
            return active_for_cwd(vault, args.cwd)
        if args.session_command == "pause":
            return pause_session(
                vault,
                args.id,
                claude_session_id=args.claude_session_id,
                transcript_path=args.transcript_path,
                reason=args.reason,
            )
        return resume_session(
            vault,
            args.id,
            claude_session_id=args.claude_session_id,
            transcript_path=args.transcript_path,
        )

    if args.command == "hook":
        try:
            event = json.load(sys.stdin)
        except (json.JSONDecodeError, OSError) as exc:
            raise DevMindError(f"hook input must be valid JSON: {exc}") from exc
        if not isinstance(event, dict):
            raise DevMindError("hook input must be a JSON object")
        if args.hook_command == "session-start":
            return hook_session_start(event)
        hook_session_end(event)
        return None

    if args.command == "case":
        vault = _vault_path(args.vault)
        if args.case_command == "create":
            return create_case(vault, _read_json_file(args.json))
        if args.case_command == "update":
            return update_case(vault, args.id, _read_json_file(args.json))
        return get_case(vault, args.id)

    if args.command == "evidence":
        vault = _vault_path(args.vault)
        if args.evidence_command == "record":
            return record_evidence(vault, _read_json_file(args.json))
        return get_evidence(vault, args.id)

    if args.command == "knowledge":
        vault = _vault_path(args.vault)
        if args.knowledge_command == "consolidate":
            return consolidate_knowledge(vault, _read_json_file(args.json))
        if args.knowledge_command == "get":
            return get_knowledge(vault, args.id)
        if args.knowledge_command == "find":
            return find_knowledge(vault, args.name)
        if args.knowledge_command == "outline":
            return get_knowledge_outline(vault, args.id)
        if args.knowledge_command == "section-upsert":
            section = _read_json_file(args.json)
            return upsert_knowledge_section(
                vault,
                args.id,
                learning_session_id=args.learning_session_id,
                heading_path=section.get("heading_path"),
                content=(
                    str(section["content"])
                    if section.get("content") is not None
                    else None
                ),
                teaching_markdown=(
                    str(section["teaching_markdown"])
                    if section.get("teaching_markdown") is not None
                    else None
                ),
                preview_summary=(
                    str(section["preview_summary"])
                    if section.get("preview_summary") is not None
                    else None
                ),
                block_id=section.get("block_id"),
                concept=section.get("concept"),
                expected_revision=section.get("expected_revision"),
                expected_content_hash=section.get("expected_content_hash"),
                source_refs=section.get("source_refs"),
                source_commit=section.get("source_commit"),
            )
        return query_knowledge(vault, args.query)

    if args.command == "learning":
        vault = _vault_path(args.vault)
        if args.learning_command == "start":
            return start_learning_case(
                vault,
                args.project_source_id,
                args.feature_id,
                claude_session_id=args.claude_session_id,
                transcript_path=args.transcript_path,
                knowledge_title=args.knowledge_title,
                knowledge_category=args.knowledge_category,
                knowledge_subject=args.knowledge_subject,
                knowledge_document_id=args.knowledge_document_id,
            )
        if args.learning_command == "coverage":
            return record_coverage(vault, args.session_id, _read_json_file(args.json))
        if args.learning_command == "source-exposure":
            return record_source_exposure(vault, args.session_id, _read_json_file(args.json))
        if args.learning_command == "question-check":
            return check_question(vault, args.session_id, _read_json_file(args.json))
        if args.learning_command == "assess":
            return record_assessment(vault, args.session_id, _read_json_file(args.json))
        if args.learning_command == "resume-context":
            return resume_context(vault, args.session_id)
        if args.learning_command == "checkpoint":
            return record_learning_checkpoint(vault, args.session_id, _read_json_file(args.json))
        if args.learning_command == "migrate-knowledge":
            return migrate_legacy_session_knowledge(
                vault, args.session_id, _read_json_file(args.json)
            )
        completion = _read_json_file(args.json)
        return complete_learning_case(
            vault,
            args.session_id,
            reconstruction=_required_json_string(completion, "reconstruction"),
            practice=_required_json_string(completion, "practice"),
            open_gaps=str(completion.get("open_gaps") or ""),
            practice_skipped_reason=(
                str(completion["practice_skipped_reason"])
                if completion.get("practice_skipped_reason") is not None
                else None
            ),
        )

    if args.command == "schema":
        vault = _vault_path(args.vault)
        return require_valid_vault(vault) if args.strict else validate_vault(vault)

    raise DevMindError(f"unsupported command: {args.command}")


def _vault_path(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    return get_config().vault


def _read_json_file(path: str | Path) -> dict[str, Any]:
    file_path = Path(path)
    try:
        value = json.loads(file_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DevMindError(f"cannot read JSON file {file_path}: {exc}") from exc
    if not isinstance(value, dict):
        raise DevMindError(f"JSON input must be an object: {file_path}")
    return value


def _required_json_string(value: dict[str, Any], field: str) -> str:
    result = value.get(field)
    if not isinstance(result, str):
        raise DevMindError(f"{field} must be a string")
    return result


def _extract_config_dir(arguments: list[str]) -> tuple[str | None, list[str]]:
    """Allow the global isolation flag before or after subcommands."""

    cleaned: list[str] = []
    override: str | None = None
    index = 0
    while index < len(arguments):
        argument = arguments[index]
        if argument == "--config-dir":
            if index + 1 >= len(arguments):
                raise DevMindError("--config-dir requires a path")
            override = arguments[index + 1]
            index += 2
            continue
        if argument.startswith("--config-dir="):
            override = argument.split("=", 1)[1]
            index += 1
            continue
        cleaned.append(argument)
        index += 1
    return override, cleaned
