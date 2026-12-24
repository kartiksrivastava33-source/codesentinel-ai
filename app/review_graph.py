
import json
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, StateGraph

from app.analyzers import redact, run_secret_scan
from app.github import changed_line_numbers
from app.guardrails import MAX_FINDINGS, clean_finding
from app.llm_gateway import review_with_llm
from app.mcp_client import call_mcp_tool
from app.observability import log_event
from app.schemas import Finding


class ReviewState(TypedDict, total=False):
    repo_path: str
    files: list[str]
    file_summaries: list[dict]
    findings: list[dict]
    tools_run: list[str]
    gateway: dict
    error: str
    changed_files: list[dict]
    review_context: str
    skip_static: bool
    include_complexity: bool
    complexity: dict | None

def inspect_repository(state):
    repo = Path(state["repo_path"])
    log_event("agent_node_started", node="inspect")

    result = call_mcp_tool(
        "mcp_servers.github_server",
        "list_source_files",
        {"repository_path": str(repo)},
    )

    relative = json.loads(result[0]) if result else []
    changed = {item.get("filename") for item in state.get("changed_files", [])}

    if changed:
        relative = [path for path in relative if path in changed]

    data = call_mcp_tool(
        "mcp_servers.github_server",
        "read_repository_files",
        {"repository_path": str(repo), "relative_paths": relative},
    )

    summaries = [
        {"path": row["path"], "content": redact(row["content"])}
        for row in json.loads(data[0])
    ]

    return {
        "files": [str((repo / p).resolve()) for p in relative],
        "file_summaries": summaries,
        "tools_run": ["mcp:list_source_files", "mcp:read_repository_files"],
    }


def relative_to_repo(file_path, repo):
    root = Path(repo).resolve()
    path = Path(file_path)

    try:
        return (
            path if path.is_absolute() else root / path
        ).resolve().relative_to(root).as_posix()
    except (ValueError, OSError):
        return str(file_path)


def static_analysis(state):
    if state.get("skip_static"):
        return {"findings": []}

    log_event("agent_node_started", node="static_analysis")

    repo = state["repo_path"]
    findings = []
    tools = []

    analyzer_tools = [
        ("run_ruff_tool", "ruff"),
        ("run_bandit_tool", "bandit"),
        ("run_semgrep_tool", "semgrep"),
        ("run_dependency_audit_tool", "pip-audit"),
    ]

    for tool, label in analyzer_tools:
        try:
            result = call_mcp_tool(
                "mcp_servers.analysis_server",
                tool,
                {"repository_path": repo},
            )

            if result:
                findings.extend(json.loads(result[0]))

            tools.append("mcp:" + label)

            log_event(
                "analyzer_completed",
                tool=label,
                findings=len(json.loads(result[0])) if result else 0,
            )

        except Exception as exc:
            error = str(exc)
            error_type = type(exc).__name__

            if "not installed" in error.lower() or "not found" in error.lower():
                status = "unavailable"
                event = "analyzer_unavailable"
            else:
                status = "failed"
                event = "analyzer_failed"

            tools.append(f"{label}:{status}")

            log_event(
                event,
                tool=label,
                error=error[:500],
                error_type=error_type,
            )

    for row in findings:
        if row.get("file_path"):
            row["file_path"] = relative_to_repo(row["file_path"], repo)

        if row.get("evidence"):
            row["evidence"] = redact(row["evidence"])

    changed = {
        item.get("filename")
        for item in state.get("changed_files", [])
    }

    if changed:
        filtered = []

        for row in findings:
            file_path = row.get("file_path")

            if not file_path:
                if (
                    row.get("category") == "dependency_security"
                    and changed.intersection(
                        {"requirements.txt", "requirements-dev.txt"}
                    )
                ):
                    filtered.append(row)

                continue

            if file_path in changed:
                filtered.append(row)

        findings = filtered

    findings.extend(
        [
            f.model_dump()
            for f in run_secret_scan(
                Path(repo),
                [Path(p) for p in state.get("files", [])],
            )
        ]
    )

    if any(
        Path(repo, name).exists()
        for name in ["tests", "test", "pytest.ini", "pyproject.toml"]
    ):
        tools.append("test-suite-detected-not-executed")

    return {
        "findings": findings,
        "tools_run": state.get("tools_run", []) + tools,
    }


def llm_review(state):
    log_event("agent_node_started", node="llm_review")

    findings = state.get("findings", []).copy()
    include_complexity = state.get("include_complexity", False)

    try:
        result = review_with_llm(
            state.get("file_summaries", []),
            state.get("changed_files", []),
            state.get("review_context", ""),
            include_complexity=include_complexity,
        )

        if include_complexity:
            rows, usage, complexity = result
        else:
            rows, usage = result
            complexity = None

        for row in rows:
            try:
                item = Finding(**row).model_dump()
                item["source"] = "llm"
                findings.append(item)
            except Exception:
                continue

        return {
            "findings": findings,
            "gateway": usage,
            "complexity": complexity,
            "llm_status": "completed",
        }

    except Exception as exc:
        error = str(exc)[:500]

        log_event(
            "llm_review_failed",
            error=error,
            error_type=type(exc).__name__,
        )

        return {
            "findings": findings,
            "gateway": {
                "status": "failed",
                "error": error,
            },
            "complexity": None,
            "llm_status": "failed",
            "error": error,
        }

def validate_findings(state):
    root = Path(state["repo_path"]).resolve()

    allowed = {
        str(Path(path).resolve().relative_to(root)).replace("\\", "/")
        for path in state.get("files", [])
    }

    seen = set()
    output = []
    changed_files = state.get("changed_files", [])
    allowed_changed_lines = (
        changed_line_numbers(changed_files) if changed_files else {}
    )

    rank = {
        "critical": 0,
        "high": 1,
        "medium": 2,
        "low": 3,
        "info": 4,
    }

    for raw in sorted(
        state.get("findings", []),
        key=lambda r: rank.get(r.get("severity"), 2),
    ):
        if len(output) >= MAX_FINDINGS:
            break

        row = clean_finding(raw)

        if not row:
            continue

        path = row.get("file_path")

        if path:
            candidate = Path(path)

            if candidate.is_absolute() or ".." in candidate.parts:
                continue

            normalized = str(candidate).replace("\\", "/")

            if normalized not in allowed:
                continue

            if changed_files and row.get("line") is not None:
                if row["line"] not in allowed_changed_lines.get(
                    normalized, set()
                ):
                    continue

            row["file_path"] = normalized

        key = (
            row["title"],
            row.get("file_path"),
            row.get("line"),
            row["source"],
        )

        if key not in seen:
            seen.add(key)
            output.append(row)

    log_event(
        "findings_validated",
        received=len(state.get("findings", [])),
        accepted=len(output),
    )

    return {"findings": output}


def build_graph():
    graph = StateGraph(ReviewState)

    for name, fn in [
        ("inspect", inspect_repository),
        ("analysis", static_analysis),
        ("llm", llm_review),
        ("validate", validate_findings),
    ]:
        graph.add_node(name, fn)

    graph.set_entry_point("inspect")
    graph.add_edge("inspect", "analysis")
    graph.add_edge("analysis", "llm")
    graph.add_edge("llm", "validate")
    graph.add_edge("validate", END)

    return graph.compile()


review_graph = build_graph()
