"""Conservative, evidence-backed Project Index construction."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from .atomic import atomic_write_json
from .errors import DevMindError
from .project import get_project, register_project, resolve_project, update_project
from .util import absolute_path, relative_posix, utc_now


INDEX_SCHEMA = "devmind.project-index.v1"
ANALYZER_VERSION = "devmind.analyzer.v1"
IGNORED_DIRECTORIES = {
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".vscode",
    "node_modules",
    "vendor",
    "dist",
    "build",
    "coverage",
    ".next",
    ".nuxt",
    ".venv",
    "venv",
    "__pycache__",
}
TEXT_SUFFIXES = {
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
    ".py",
    ".rb",
    ".go",
    ".rs",
    ".java",
    ".kt",
    ".php",
    ".cs",
    ".sql",
    ".md",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
}
SOURCE_SUFFIXES = TEXT_SUFFIXES - {".md", ".json", ".yaml", ".yml", ".toml"}
ROUTE_PATTERNS = (
    re.compile(
        r"\b(?:app|router|server)\s*\.\s*(get|post|put|patch|delete)\s*\(\s*['\"]([^'\"]+)['\"]",
        re.IGNORECASE,
    ),
    re.compile(
        r"@(?:app|router|blueprint)\s*\.\s*(get|post|put|patch|delete)\s*\(\s*['\"]([^'\"]+)['\"]",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:Route|MapMethods?)\s*\(\s*['\"]([^'\"]+)['\"]\s*,\s*['\"](GET|POST|PUT|PATCH|DELETE)['\"]",
        re.IGNORECASE,
    ),
)
DOCUMENTED_FEATURE = re.compile(r"^\s*(?:[-*]\s*)?Feature\s*:\s*(.+?)\s*$", re.IGNORECASE)
EVIDENCE_KIND_LABELS = {
    "frontend": "前端",
    "api_route": "API 路由",
    "api": "API 层",
    "service": "服务层",
    "persistence": "持久化层",
    "implementation": "实现层",
    "test": "测试",
    "documentation": "文档",
}


def analyze_project(
    vault: str | Path,
    project_id: str,
    *,
    max_files: int = 5000,
    force: bool = False,
) -> dict[str, Any]:
    vault_root = absolute_path(vault)
    source = get_project(vault_root, project_id)
    project_root = absolute_path(source["path"])
    if not project_root.is_dir():
        raise DevMindError(f"Project Source path is unavailable: {project_root}")
    refreshed = resolve_project(project_root, vault_root)
    if refreshed.get("registered") and refreshed.get("id") == project_id:
        source = register_project(vault_root, refreshed)
    cached_path = index_path(vault_root, project_id)
    if not force and source.get("current_commit") and cached_path.is_file():
        cached = read_project_index(vault_root, project_id)
        if (
            cached.get("analyzer_version") == ANALYZER_VERSION
            and cached.get("analyzed_commit") == source.get("current_commit")
        ):
            return cached
    files, truncated = _scan_files(project_root, max_files=max_files)
    text = _read_text_files(project_root, files)
    features, limitations = discover_features(project_root, text)
    index = {
        "schema": INDEX_SCHEMA,
        "analyzer_version": ANALYZER_VERSION,
        "project_source_id": project_id,
        "root": str(project_root),
        "remote": source.get("remote"),
        "analyzed_commit": source.get("current_commit"),
        "generated_at": utc_now(),
        "structure": {
            "file_count": len(files),
            "truncated": truncated,
            "top_level": sorted({path.parts[0] for path in files if path.parts}),
            "files": [path.as_posix() for path in files],
        },
        "major_modules": _major_modules(files),
        "stack_facts": _stack_facts(project_root, files, text),
        "feature_inventory": features,
        "analysis_limitations": limitations
        + ([f"structure scan stopped at {max_files} files"] if truncated else []),
    }
    validate_project_index(index, project_root)
    atomic_write_json(index_path(vault_root, project_id), index)
    update_project(
        vault_root,
        project_id,
        {"last_analyzed_commit": source.get("current_commit")},
    )
    return index


def read_project_index(vault: str | Path, project_id: str) -> dict[str, Any]:
    path = index_path(absolute_path(vault), project_id)
    try:
        index = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise DevMindError(f"Project Index is missing for {project_id}; run project analyze") from exc
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DevMindError(f"cannot read Project Index {path}: {exc}") from exc
    source = get_project(vault, project_id)
    validate_project_index(index, absolute_path(source["path"]))
    return index


def write_project_index(
    vault: str | Path, project_id: str, value: dict[str, Any]
) -> dict[str, Any]:
    vault_root = absolute_path(vault)
    source = get_project(vault_root, project_id)
    index = dict(value)
    index.setdefault("schema", INDEX_SCHEMA)
    index.setdefault("analyzer_version", "agent-authored")
    index["project_source_id"] = project_id
    index["root"] = source["path"]
    index.setdefault("generated_at", utc_now())
    index.setdefault("feature_inventory", [])
    index.setdefault("analysis_limitations", [])
    validate_project_index(index, absolute_path(source["path"]))
    atomic_write_json(index_path(vault_root, project_id), index)
    return index


def validate_project_index(index: dict[str, Any], project_root: str | Path) -> None:
    root = absolute_path(project_root)
    if index.get("schema") != INDEX_SCHEMA:
        raise DevMindError(f"unsupported Project Index schema: {index.get('schema')!r}")
    features = index.get("feature_inventory")
    if not isinstance(features, list):
        raise DevMindError("Project Index feature_inventory must be a list")
    seen: set[str] = set()
    for feature in features:
        if not isinstance(feature, dict):
            raise DevMindError("every Feature must be an object")
        feature_id = feature.get("id")
        if not isinstance(feature_id, str) or not feature_id:
            raise DevMindError("every Feature requires a stable id")
        if feature_id in seen:
            raise DevMindError(f"duplicate Feature id: {feature_id}")
        seen.add(feature_id)
        if not isinstance(feature.get("name"), str) or not feature["name"].strip():
            raise DevMindError(f"Feature {feature_id} requires a name")
        status = feature.get("status")
        if status not in {"verified", "documented_unverified"}:
            raise DevMindError(f"Feature {feature_id} has invalid status {status!r}")
        evidence = feature.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            raise DevMindError(f"Feature {feature_id} requires evidence locations")
        kinds: set[str] = set()
        paths: set[str] = set()
        for location in evidence:
            if not isinstance(location, dict):
                raise DevMindError(f"Feature {feature_id} evidence must be objects")
            relative = location.get("relative_path")
            kind = location.get("kind")
            if not isinstance(relative, str) or not relative:
                raise DevMindError(f"Feature {feature_id} evidence requires relative_path")
            candidate = (root / relative).resolve(strict=False)
            try:
                candidate.relative_to(root)
            except ValueError as exc:
                raise DevMindError(f"Feature {feature_id} evidence escapes project: {relative}") from exc
            if not candidate.is_file():
                raise DevMindError(f"Feature {feature_id} evidence does not exist: {relative}")
            if not isinstance(kind, str) or not kind:
                raise DevMindError(f"Feature {feature_id} evidence requires kind")
            kinds.add(kind)
            paths.add(relative)
        production_kinds = kinds - {"documentation", "test"}
        if status == "verified" and (len(paths) < 2 or len(production_kinds) < 2):
            raise DevMindError(
                f"verified Feature {feature_id} needs at least two files across two production evidence kinds"
            )


def discover_features(
    project_root: Path, text_files: dict[Path, str]
) -> tuple[list[dict[str, Any]], list[str]]:
    routes: list[tuple[str, str, Path, int]] = []
    for relative, text in text_files.items():
        if relative.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        for line_no, line in enumerate(text.splitlines(), start=1):
            for pattern_index, pattern in enumerate(ROUTE_PATTERNS):
                for match in pattern.finditer(line):
                    if pattern_index == 2:
                        route, method = match.group(1), match.group(2)
                    else:
                        method, route = match.group(1), match.group(2)
                    if route.startswith("/"):
                        routes.append((method.upper(), route, relative, line_no))

    features: list[dict[str, Any]] = []
    verified_keys: set[str] = set()
    unverified_routes = 0
    for method, route, declaration, line_no in sorted(set(routes)):
        key = f"{method} {route}"
        token = _route_token(route)
        evidence = [
            {
                "relative_path": declaration.as_posix(),
                "kind": "api_route",
                "symbol": key,
                "lines": str(line_no),
            }
        ]
        if token:
            for relative, text in text_files.items():
                if relative == declaration or relative.suffix.lower() not in TEXT_SUFFIXES:
                    continue
                haystack = f"{relative.as_posix()}\n{text}".lower()
                if token not in haystack:
                    continue
                kind = _evidence_kind(relative)
                evidence.append({"relative_path": relative.as_posix(), "kind": kind})
        evidence = _deduplicate_evidence(evidence)
        kinds = {item["kind"] for item in evidence}
        production_kinds = kinds - {"documentation", "test"}
        if len(evidence) < 2 or len(production_kinds) < 2:
            unverified_routes += 1
            continue
        feature_id = "feature_" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
        features.append(
            {
                "id": feature_id,
                "name": key,
                "status": "verified",
                "goal": f"处理真实项目端点 `{key}`",
                "flow_summary": " → ".join(
                    EVIDENCE_KIND_LABELS.get(kind, kind) for kind in _ordered_kinds(kinds)
                ),
                "learning_value": _learning_value(kinds),
                "learning_value_reason": f"跨越 {len(kinds)} 种已验证证据类型",
                "evidence": evidence,
            }
        )
        verified_keys.add(key.casefold())

    for relative, text in text_files.items():
        if relative.name.casefold() not in {"readme.md", "features.md"}:
            continue
        for line_no, line in enumerate(text.splitlines(), start=1):
            match = DOCUMENTED_FEATURE.match(line)
            if not match:
                continue
            name = match.group(1).strip()
            if name.casefold() in verified_keys:
                continue
            feature_id = "feature_doc_" + hashlib.sha1(name.casefold().encode("utf-8")).hexdigest()[:12]
            features.append(
                {
                    "id": feature_id,
                    "name": name,
                    "status": "documented_unverified",
                    "goal": None,
                    "flow_summary": None,
                    "learning_value": "low",
                    "learning_value_reason": "文档声明尚无经过交叉验证的实现链路",
                    "evidence": [
                        {
                            "relative_path": relative.as_posix(),
                            "kind": "documentation",
                            "lines": str(line_no),
                        }
                    ],
                }
            )

    order = {"high": 0, "medium": 1, "low": 2}
    features.sort(key=lambda item: (order[item["learning_value"]], item["name"].casefold()))
    limitations = []
    if unverified_routes:
        limitations.append(
            f"{unverified_routes} 个路由声明缺少足够的跨模块证据，已暂不列入"
        )
    if not routes:
        limitations.append("未发现当前静态分析器支持的 HTTP 路由声明")
    limitations.append(
        "动态或生成式路由以及非 HTTP 功能需要由 Agent 进一步分析并明确验证证据"
    )
    return features, limitations


def index_path(vault: str | Path, project_id: str) -> Path:
    return absolute_path(vault) / f".devmind/projects/{project_id}/index.json"


def _scan_files(root: Path, *, max_files: int) -> tuple[list[Path], bool]:
    files: list[Path] = []
    truncated = False
    stack = [root]
    while stack:
        directory = stack.pop()
        try:
            children = sorted(directory.iterdir(), key=lambda path: path.name.casefold(), reverse=True)
        except OSError:
            continue
        for child in children:
            if child.is_symlink():
                continue
            if child.is_dir():
                if child.name not in IGNORED_DIRECTORIES:
                    stack.append(child)
            elif child.is_file():
                files.append(child.relative_to(root))
                if len(files) >= max_files:
                    truncated = bool(stack) or child != children[-1]
                    return sorted(files), truncated
    return sorted(files), truncated


def _read_text_files(root: Path, files: Iterable[Path]) -> dict[Path, str]:
    result: dict[Path, str] = {}
    for relative in files:
        if relative.suffix.lower() not in TEXT_SUFFIXES:
            continue
        path = root / relative
        try:
            if path.stat().st_size > 1_000_000:
                continue
            result[relative] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
    return result


def _major_modules(files: list[Path]) -> list[dict[str, Any]]:
    counts = Counter(path.parts[0] for path in files if len(path.parts) > 1)
    return [
        {"path": name, "file_count": count}
        for name, count in sorted(counts.items(), key=lambda item: (-item[1], item[0].casefold()))
    ]


def _stack_facts(
    root: Path, files: list[Path], text_files: dict[Path, str]
) -> dict[str, Any]:
    extensions = Counter(path.suffix.lower() or "<none>" for path in files)
    manifests = [
        path.as_posix()
        for path in files
        if path.name in {"package.json", "pyproject.toml", "go.mod", "Cargo.toml", "pom.xml"}
    ]
    dependencies: list[str] = []
    package = root / "package.json"
    if package.is_file():
        try:
            data = json.loads(package.read_text(encoding="utf-8"))
            for field in ("dependencies", "devDependencies"):
                if isinstance(data.get(field), dict):
                    dependencies.extend(data[field])
        except (OSError, UnicodeError, json.JSONDecodeError):
            pass
    return {
        "extensions": dict(sorted(extensions.items())),
        "manifests": sorted(manifests),
        "declared_dependencies": sorted(set(dependencies), key=str.casefold),
    }


def _route_token(route: str) -> str | None:
    candidates = [
        segment.lower()
        for segment in route.split("/")
        if segment and not segment.startswith(":") and not segment.startswith("{")
    ]
    ignored = {"api", "v1", "v2", "v3", "health", "status"}
    for candidate in reversed(candidates):
        normalized = re.sub(r"[^a-z0-9_-]", "", candidate)
        if len(normalized) >= 3 and normalized not in ignored:
            return normalized.rstrip("s")
    return None


def _evidence_kind(path: Path) -> str:
    value = path.as_posix().casefold()
    if any(token in value for token in ("test", "spec")):
        return "test"
    if any(token in value for token in ("page", "view", "ui/", "web/", "frontend", "client")):
        return "frontend"
    if any(token in value for token in ("model", "repository", "schema", "migration", "database", "db/")):
        return "persistence"
    if any(token in value for token in ("service", "usecase", "use-case", "domain")):
        return "service"
    if any(token in value for token in ("route", "controller", "api/")):
        return "api"
    if path.suffix.lower() == ".md":
        return "documentation"
    return "implementation"


def _deduplicate_evidence(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        path = item["relative_path"]
        if path not in seen:
            seen.add(path)
            result.append(item)
    return result


def _ordered_kinds(kinds: set[str]) -> list[str]:
    order = ["frontend", "api_route", "api", "service", "implementation", "persistence", "test"]
    return [kind for kind in order if kind in kinds]


def _learning_value(kinds: set[str]) -> str:
    if len(kinds) >= 4:
        return "high"
    if len(kinds) >= 3:
        return "medium"
    return "low"
