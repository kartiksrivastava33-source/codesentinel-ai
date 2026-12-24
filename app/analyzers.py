
"""Static analysis and lightweight secret scanning for repository checkouts."""

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from app.schemas import Finding


EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "build",
    "dist",
    ".idea",
    ".vscode",
}



def _run(command, cwd, timeout=45):
    """Run an analyzer without allowing it to consume MCP server input."""
    import subprocess
    from pathlib import Path

    try:
        result = subprocess.run(
            command,
            cwd=Path(cwd),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

        if result.stdout.strip():
            return result.stdout

        if result.returncode != 0:
            raise RuntimeError(
                result.stderr.strip()
                or f"Command failed with exit code {result.returncode}"
            )

        return result.stdout

    except subprocess.TimeoutExpired:
        raise RuntimeError(
            f"{command[0]} timed out after {timeout} seconds."
        ) from None


def _python_files(repo: Path) -> list[str]:
    """Find Python files throughout the repository, including its root."""
    files = []

    for path in repo.rglob("*.py"):
        if not path.is_file() or path.is_symlink():
            continue

        if any(part in EXCLUDED_DIRS for part in path.parts):
            continue

        try:
            relative_path = path.relative_to(repo)
            files.append(relative_path.as_posix())
        except ValueError:
            continue

    return sorted(files)


def run_ruff(repository_path: str | Path) -> list[Finding]:
    repo = Path(repository_path).resolve()

    if not shutil.which("ruff"):
        raise RuntimeError("ruff is not installed or not available in PATH.")

    output = _run(
        ["ruff", "check", str(repo), "--output-format", "json"],
        cwd=repo,
        timeout=120,
    )

    try:
        results = json.loads(output or "[]")
    except json.JSONDecodeError as exc:
        raise RuntimeError("Ruff returned invalid JSON.") from exc

    findings = []

    for item in results:
        location = item.get("location") or {}
        message = item.get("message", "Code quality issue detected.")

        findings.append(
            Finding(
                title=f"Ruff: {item.get('code') or 'RUFF'}",
                description=message,
                severity="medium",
                category="quality",
                file_path=item.get("filename"),
                line=location.get("row"),
                source="ruff",
                evidence=message,
                recommendation="Resolve the reported Ruff issue.",
                confidence=0.95,
            )
        )

    return findings



def run_bandit(repository_path: str | Path) -> list[Finding]:
    repo = Path(repository_path).resolve()

    if not shutil.which("bandit"):
        raise RuntimeError("Bandit is not installed or not available in PATH.")

    targets = _python_files(repo)

    if not targets:
        return []

    output = _run(
        ["bandit", "-n", "1", "-f", "json", "-q", *targets],
        cwd=repo,
        timeout=60,
    )

    try:
        data = json.loads(output or "{}")
    except json.JSONDecodeError as exc:
        raise RuntimeError("Bandit returned invalid JSON.") from exc

    findings = []

    for item in data.get("results", []):
        findings.append(
            Finding(
                title=f"{item.get('test_id')}: {item.get('test_name')}",
                description=item.get("issue_text", ""),
                severity=item.get("issue_severity", "medium").lower(),
                category="security",
                file_path=item.get("filename"),
                line=item.get("line_number"),
                source="bandit",
                evidence=item.get("code"),
                recommendation="Review the flagged code and apply the appropriate security fix.",
                confidence=0.9 if item.get("issue_confidence") == "HIGH" else 0.7,
            )
        )

    return findings


def _semgrep_severity(item: dict) -> str:
    metadata = (item.get("extra") or {}).get("metadata") or {}

    impact = str(
        metadata.get("impact")
        or metadata.get("severity")
        or "medium"
    ).lower()

    mapping = {
        "critical": "critical",
        "high": "high",
        "medium": "medium",
        "moderate": "medium",
        "low": "low",
        "info": "info",
        "warning": "medium",
        "error": "high",
    }

    return mapping.get(impact, "medium")


def run_semgrep(repository_path: str | Path) -> list[Finding]:
    repo = Path(repository_path).resolve()

    if not shutil.which("semgrep"):
        raise RuntimeError("Semgrep is not installed or not available in PATH.")

    targets = _python_files(repo)

    if not targets:
        return []

    output = _run(
        [
            "semgrep",
            "scan",
            "--config",
            "p/python",
            "--json",
            "--quiet",
            "--jobs",
            "1",
            *targets,
        ],
        cwd=repo,
        timeout=60,
    )

    try:
        data = json.loads(output or "{}")
    except json.JSONDecodeError as exc:
        raise RuntimeError("Semgrep returned invalid JSON.") from exc

    findings = []

    for item in data.get("results", []):
        extra = item.get("extra") or {}

        findings.append(
            Finding(
                title=item.get("check_id", "Semgrep finding").split(".")[-1],
                description=extra.get(
                    "message",
                    "Potential issue detected by Semgrep.",
                ),
                severity=_semgrep_severity(item),
                category="security",
                file_path=item.get("path"),
                line=(item.get("start") or {}).get("line"),
                source="semgrep",
                evidence=extra.get("lines"),
                recommendation="Review the Semgrep finding and apply the appropriate security fix.",
                confidence=0.9,
            )
        )

    return findings



PINNED = re.compile(
    r"^([A-Za-z0-9_.-]+(?:\[[A-Za-z0-9_,.-]+\])?==[A-Za-z0-9_.+!-]+)"
)


def run_dependency_audit(
    repository_path: str | Path,
) -> list[Finding]:
    """Audit exactly pinned requirements without installing target dependencies."""
    repo = Path(repository_path).resolve()

    if not shutil.which("pip-audit"):
        raise RuntimeError(
            "pip-audit is not installed or not available in PATH."
        )

    findings = []

    manifests = (
        repo / "requirements.txt",
        repo / "requirements-dev.txt",
    )

    for manifest in manifests:
        if manifest.is_symlink() or not manifest.is_file():
            continue

        lines = manifest.read_text(
            encoding="utf-8",
            errors="ignore",
        ).splitlines()

        pins = [
            match.group(1)
            for line in lines
            if (match := PINNED.match(line.strip()))
        ]

        if not pins:
            continue

        with tempfile.TemporaryDirectory(
            prefix="codesentinel-audit-"
        ) as tmp:
            safe = Path(tmp) / "pins.txt"

            # Write actual newlines between package requirements.
            safe.write_text(
                "\n".join(pins),
                encoding="utf-8",
            )

            output = _run(
                [
                    "pip-audit",
                    "-r",
                    str(safe),
                    "--no-deps",
                    "--disable-pip",
                    "--format",
                    "json",
                ],
                cwd=Path(tmp),
                timeout=120,
            )

        try:
            data = json.loads(output or "{}")
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                "pip-audit returned invalid JSON."
            ) from exc

        for item in data.get("dependencies", []):
            for vuln in item.get("vulns", []):
                fixes = vuln.get("fix_versions") or []

                findings.append(
                    Finding(
                        title=(
                            f"Vulnerable dependency: "
                            f"{item.get('name')} {item.get('version')}"
                        ),
                        description=(
                            f"{vuln.get('id', 'Known vulnerability')}: "
                            f"{vuln.get('description', '')}"
                        )[:3500],
                        severity="high",
                        category="dependency_security",
                        file_path=manifest.name,
                        source="pip-audit",
                        evidence=", ".join(fixes) or None,
                        recommendation=(
                            "Upgrade to a fixed version listed by "
                            "the advisory and rerun the audit."
                        ),
                        confidence=0.98,
                    )
                )

    return findings



SECRET = re.compile(
    r"""(?im)^(\s*(?:export\s+)?(?:[A-Za-z_]\w*\.)*(?:api[_-]?key|secret|password|token)\w*\s*[:=]\s*)(['"])[^'"\r\n]{12,}\2"""
)



def redact(text: str) -> str:
    """Mask credential values before storage or LLM analysis."""
    return SECRET.sub(
        r"\1\2[REDACTED]\2",
        text,
    )


def run_secret_scan(
    repository_path: str | Path,
    files: list[str | Path],
) -> list[Finding]:
    """Detect common hard-coded credentials without following paths outside the repo."""
    repo = Path(repository_path).resolve()
    findings = []

    for candidate in files:
        try:
            path = Path(candidate).resolve()

            relative_path = path.relative_to(repo)

            if path.is_symlink() or not path.is_file():
                continue

            content = path.read_text(
                encoding="utf-8",
                errors="ignore",
            )

            for number, line in enumerate(content.splitlines(), 1):
                if SECRET.search(line):
                    findings.append(
                        Finding(
                            title="Possible hard-coded secret",
                            description=(
                                "A value resembling a credential "
                                "is assigned directly in source code."
                            ),
                            severity="high",
                            category="secret_exposure",
                            file_path=relative_path.as_posix(),
                            line=number,
                            source="secret-scan",
                            evidence=redact(line.strip())[:300],
                            recommendation=(
                                "Move the value to an environment "
                                "variable or secret manager and "
                                "rotate it if real."
                            ),
                            confidence=0.75,
                        )
                    )

                    if len(findings) >= 30:
                        return findings

        except (OSError, ValueError):
            continue

    return findings
