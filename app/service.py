
import json
import shutil
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings
from app.database import ReviewRecord, SessionLocal
from app.github import fetch_pull_request
from app.observability import log_event
from app.repository import clone_repository
from app.review_graph import review_graph


def save_report(report, branch, created):
    db = SessionLocal()

    try:
        db.add(
            ReviewRecord(
                id=report["review_id"],
                repository_url=report["repository_url"],
                branch=branch,
                status=report["status"],
                report_json=json.dumps(report),
                created_at=created,
                files_scanned=report["files_scanned"],
            )
        )
        db.commit()
    finally:
        db.close()


def run_review(repository_url=None, branch=None, pull_request_url=None):
    review_id = str(uuid.uuid4())
    repo_path = None
    created = datetime.now(timezone.utc).isoformat()
    pr = None

    log_event(
        "review_started",
        review_id=review_id,
        target=pull_request_url or repository_url,
    )

    try:
        pull_number = None

        if pull_request_url:
            pr = fetch_pull_request(pull_request_url)
            repository_url = pr["repository_url"]
            pull_number = pr["number"]

        repo_path, normalized = clone_repository(
            repository_url,
            branch,
            pull_number,
        )

        state = review_graph.invoke(
            {
                "repo_path": str(repo_path),
                "changed_files": pr["files"] if pr else [],
            }
        )

        findings = state.get("findings", [])
        files_scanned = len(state.get("files", []))
        gateway = state.get("gateway", {})

        llm_failed = (
            state.get("llm_status") == "failed"
            or bool(state.get("error"))
        )

        llm_disabled = not settings.llm_enabled

        status = (
            "partial"
            if llm_failed or llm_disabled
            else "completed"
        )

        summary = (
            f"Scanned {files_scanned} source files and "
            f"identified {len(findings)} candidate findings."
        )

        if pr:
            summary = (
                f"PR #{pr['number']}: {pr['title']}. "
                + summary
                + f" GitHub lists {len(pr['files'])} changed files; "
                "line-specific findings are restricted to added/modified "
                "lines present in the returned diff."
            )

        if llm_failed:
            summary += (
                " LLM review failed. Static-analysis findings, if any, "
                "were preserved. This is not a clean review."
            )

        elif llm_disabled:
            summary += (
                " LLM review is disabled. Logic bugs may not have "
                "been checked."
            )

        report = {
            "review_id": review_id,
            "repository_url": normalized,
            "pull_request_url": pull_request_url,
            "pull_request": pr,
            "review_scope": "changed_files" if pr else "repository",
            "test_guidance": (
                "Test suites are detected but not executed. Run the "
                "repository's documented test command in an isolated environment."
            ),
            "fix_policy": (
                "Suggestions only; CodeSentinel does not modify files "
                "or apply patches automatically."
            ),
            "branch": branch,
            "status": status,
            "summary": summary,
            "findings": findings,
            "feedback": [],
            "files_scanned": files_scanned,
            "tools_run": state.get("tools_run", []),
            "gateway": gateway,
            "created_at": created,
        }

        log_event(
            "review_completed",
            review_id=review_id,
            files_scanned=files_scanned,
            findings=len(findings),
            status=status,
            gateway=gateway,
        )

    except Exception as exc:
        report = {
            "review_id": review_id,
            "repository_url": repository_url or "",
            "pull_request_url": pull_request_url,
            "branch": branch,
            "status": "failed",
            "summary": str(exc)[:500],
            "findings": [],
            "feedback": [],
            "files_scanned": 0,
            "tools_run": [],
            "gateway": {},
            "created_at": created,
        }

        log_event(
            "review_failed",
            review_id=review_id,
            error=str(exc)[:300],
        )

    finally:
        if repo_path:
            shutil.rmtree(repo_path, ignore_errors=True)

    save_report(report, branch, created)

    return report


def get_review(review_id):
    db = SessionLocal()

    try:
        row = db.get(ReviewRecord, review_id)
        return json.loads(row.report_json) if row else None
    finally:
        db.close()


def add_finding_feedback(review_id, finding_index, decision, note=""):
    db = SessionLocal()

    try:
        row = db.get(ReviewRecord, review_id)

        if not row:
            return None

        report = json.loads(row.report_json)

        if not isinstance(finding_index, int) or not (
            0 <= finding_index < len(report.get("findings", []))
        ):
            raise IndexError("Finding index does not exist.")

        report.setdefault("feedback", []).append(
            {
                "finding_index": finding_index,
                "decision": decision,
                "note": note,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )

        row.report_json = json.dumps(report)
        db.commit()

        return report

    finally:
        db.close()


LANGUAGE_SUFFIX = {
    "python": ".py",
    "javascript": ".js",
    "typescript": ".ts",
    "java": ".java",
    "cpp": ".cpp",
    "c": ".c",
    "go": ".go",
    "rust": ".rs",
}


def run_snippet_review(code: str, language: str, problem_context: str = ""):
    """Review pasted code without executing it."""

    if language not in LANGUAGE_SUFFIX:
        raise ValueError("Unsupported language.")

    if len(code.encode("utf-8")) > 50_000:
        raise ValueError("Code snippet exceeds the 50 KB limit.")

    if not code.strip():
        raise ValueError("Code cannot be empty.")

    review_id = str(uuid.uuid4())
    created = datetime.now(timezone.utc).isoformat()

    with tempfile.TemporaryDirectory(
        prefix="codesentinel-snippet-"
    ) as tmp:

        repo = Path(tmp)
        filename = "solution" + LANGUAGE_SUFFIX[language]

        (repo / filename).write_text(code, encoding="utf-8")

        state = review_graph.invoke(
            {
                "repo_path": str(repo),
                "changed_files": [],
                "review_context": (
                    "Review this as a coding-platform solution. "
                    "Check algorithmic correctness, edge cases, "
                    "time complexity, space complexity and likely "
                    "constraint failures.\n"
                    + problem_context[:2000]
                ),
                "include_complexity": True,
            }
        )

        findings = state.get("findings", [])
        gateway = state.get("gateway", {})

        llm_failed = (
            state.get("llm_status") == "failed"
            or bool(state.get("error"))
        )

        llm_disabled = not settings.llm_enabled

        status = (
            "partial"
            if llm_failed or llm_disabled
            else "completed"
        )

        summary = (
            f"Reviewed one {language} code snippet and identified "
            f"{len(findings)} candidate findings."
        )

        if llm_failed:
            summary += (
                " LLM review failed, so this is not a clean result. "
                "Static-analysis findings, if any, were preserved: "
                + str(state.get("error", "Gateway unavailable"))[:300]
            )

        elif llm_disabled:
            summary += (
                " LLM review is disabled, so logic bugs were not checked."
            )

        report = {
            "review_id": review_id,
            "repository_url": f"snippet://{language}",
            "pull_request_url": None,
            "pull_request": None,
            "review_scope": "code_snippet",
            "language": language,
            "status": status,
            "summary": summary,
            "findings": findings,
            "complexity": state.get("complexity"),
            "feedback": [],
            "files_scanned": len(state.get("files", [])),
            "tools_run": state.get("tools_run", []),
            "gateway": gateway,
            "test_guidance": (
                "Code was not executed. Test it on the coding platform "
                "or in a safe local environment."
            ),
            "fix_policy": (
                "Suggestions only; CodeSentinel does not modify "
                "or execute the snippet."
            ),
            "created_at": created,
        }

    save_report(report, None, created)

    log_event(
        "review_completed",
        review_id=review_id,
        files_scanned=report["files_scanned"],
        findings=len(report["findings"]),
        status=report["status"],
        gateway=report["gateway"],
    )

    return report
