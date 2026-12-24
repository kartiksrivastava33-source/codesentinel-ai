import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path
from urllib.parse import urlparse

from app.config import settings

SOURCE_SUFFIXES = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".java",
    ".go",
    ".rs",
    ".cpp",
    ".c",
    ".h",
    ".hpp",
    ".cs",
    ".php",
    ".rb",
    ".swift",
    ".kt",
    ".sql",
    ".yaml",
    ".yml",
    ".sh",
    ".html",
    ".css",
}
SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "dist",
    "build",
    "vendor",
    ".next",
    "coverage",
    ".tox",
}


def parse_github_repo_url(url: str) -> tuple[str, str]:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or parsed.netloc.lower() not in {
        "github.com",
        "www.github.com",
    }:
        raise ValueError("Only public github.com URLs are supported.")
    parts = [p for p in parsed.path.strip("/").split("/") if p]
    if len(parts) != 2:
        raise ValueError("Use a repository URL: https://github.com/owner/repository")
    owner, repo = parts
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]+", repo):
        raise ValueError("Invalid GitHub owner or repository name.")
    return owner, repo.removesuffix(".git")


def normalize_github_url(url: str) -> str:
    owner, repo = parse_github_repo_url(url)
    return f"https://github.com/{owner}/{repo}.git"


def _run_git(args: list[str], cwd: Path | None = None):
    return subprocess.run(
        args,
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
        timeout=settings.clone_timeout_seconds,
    )


def clone_repository(url: str, branch: str | None = None, pull_number: int | None = None):
    clone_url = normalize_github_url(url)
    Path(settings.workspace_dir).mkdir(parents=True, exist_ok=True)
    target = Path(settings.workspace_dir) / str(uuid.uuid4())
    command = ["git", "clone", "--depth", "1", "--filter=blob:none"]
    if branch:
        if not re.fullmatch(r"[A-Za-z0-9_./-]+", branch) or branch.startswith("-"):
            raise ValueError("Invalid branch name.")
        command += ["--branch", branch]
    command += [clone_url, str(target)]
    try:
        _run_git(command)
        if pull_number is not None:
            if pull_number < 1:
                raise ValueError("Pull request number must be positive.")
            _run_git(["git", "fetch", "--depth", "1", "origin", f"pull/{pull_number}/head"])
            _run_git(["git", "checkout", "FETCH_HEAD"], cwd=target)
        # Enforce a checkout-size cap and clean up oversized repositories immediately.
        total_bytes = 0
        for current, dirs, names in os.walk(target):
            dirs[:] = [d for d in dirs if d != ".git"]
            for name in names:
                candidate = Path(current) / name
                if candidate.is_symlink():
                    continue
                try:
                    total_bytes += candidate.stat().st_size
                except OSError:
                    continue
                if total_bytes > settings.max_repo_size_mb * 1024 * 1024:
                    raise ValueError(
                        f"Repository checkout exceeds MAX_REPO_SIZE_MB ({settings.max_repo_size_mb} MB)."
                    )
    except subprocess.TimeoutExpired:
        shutil.rmtree(target, ignore_errors=True)
        raise ValueError("Repository operation timed out.") from None
    except subprocess.CalledProcessError as exc:
        shutil.rmtree(target, ignore_errors=True)
        raise ValueError(f"Git operation failed: {(exc.stderr or '')[-400:]}") from exc
    except Exception:
        shutil.rmtree(target, ignore_errors=True)
        raise
    return target, clone_url


def collect_source_files(repo: Path):
    selected, total = [], 0
    for current, dirs, names in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        for name in sorted(names):
            path = Path(current) / name
            if path.is_symlink():
                continue
            if path.suffix.lower() not in SOURCE_SUFFIXES:
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if (
                size > settings.max_file_size_kb * 1024
                or total + size > settings.max_repo_size_mb * 1024 * 1024
            ):
                continue
            selected.append(path)
            total += size
            if len(selected) >= settings.max_files:
                return selected
    return selected


def read_text(path: Path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
