import json
import shutil
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from app.analyzers import run_bandit, run_dependency_audit, run_ruff, run_semgrep

mcp = FastMCP("codesentinel-analysis")


def _require(command):
    """Fail loudly so a missing analyzer is never reported as having run."""
    if not shutil.which(command):
        raise RuntimeError(f"{command} is not installed")


@mcp.tool()
def run_ruff_tool(repository_path: str) -> str:
    """Run Ruff and return structured lint findings."""
    _require("ruff")
    return json.dumps([f.model_dump() for f in run_ruff(Path(repository_path))])


@mcp.tool()
def run_bandit_tool(repository_path: str) -> str:
    """Run Bandit and return structured security findings."""
    _require("bandit")
    return json.dumps([f.model_dump() for f in run_bandit(Path(repository_path))])


@mcp.tool()
def run_semgrep_tool(repository_path: str) -> str:
    """Run Semgrep and return structured security findings."""
    _require("semgrep")
    return json.dumps([f.model_dump() for f in run_semgrep(Path(repository_path))])


@mcp.tool()
def run_dependency_audit_tool(repository_path: str) -> str:
    """Check requirements manifests for known vulnerable Python packages."""
    _require("pip-audit")
    return json.dumps([f.model_dump() for f in run_dependency_audit(Path(repository_path))])


if __name__ == "__main__":
    mcp.run()
