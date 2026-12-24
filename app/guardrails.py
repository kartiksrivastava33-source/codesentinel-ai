"""Simple input and output checks for untrusted repository content."""

import re
from pathlib import Path

MAX_FINDINGS = 100
SEVERITIES = {"critical", "high", "medium", "low", "info"}


def validate_branch(branch):
    if branch is not None:
        if (
            len(branch) > 200
            or not re.fullmatch(r"[A-Za-z0-9_./-]+", branch)
            or branch.startswith("-")
            or ".." in branch
        ):
            raise ValueError("Invalid branch name.")


def clean_finding(row):
    if not isinstance(row, dict):
        return None
    title = str(row.get("title", "")).strip()[:200]
    description = str(row.get("description", "")).strip()[:4000]
    if not title or not description:
        return None
    path = row.get("file_path")
    if path is not None:
        path = str(path).replace("\\", "/").strip()
        candidate = Path(path)
        if (
            candidate.is_absolute()
            or ".." in candidate.parts
            or re.match(r"^[A-Za-z]:", path)
            or any(ord(char) < 32 for char in path)
        ):
            return None
        path = candidate.as_posix()
        if path == ".":
            return None
    line = row.get("line")
    if line is not None:
        try:
            line = int(line)
            if line < 1:
                return None
        except (TypeError, ValueError):
            return None
    try:
        confidence = max(0.0, min(1.0, float(row.get("confidence", 0.7))))
    except (TypeError, ValueError):
        confidence = 0.7
    severity = str(row.get("severity", "medium")).lower()
    if severity not in SEVERITIES:
        severity = "medium"
    return {
        "title": title,
        "description": description,
        "severity": severity,
        "category": str(row.get("category", "quality"))[:80],
        "file_path": path,
        "line": line,
        "source": str(row.get("source", "agent"))[:40],
        "evidence": str(row.get("evidence", ""))[:1000] or None,
        "recommendation": str(row.get("recommendation", ""))[:2000] or None,
        "confidence": confidence,
    }
