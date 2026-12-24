import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from app.repository import collect_source_files, read_text

mcp = FastMCP("codesentinel-repository")


@mcp.tool()
def list_source_files(repository_path: str) -> str:
    """List bounded source files in a local repository checkout."""
    return json.dumps(
        [
            p.relative_to(repository_path).as_posix()
            for p in collect_source_files(Path(repository_path))
        ]
    )


@mcp.tool()
def read_repository_file(repository_path: str, relative_path: str) -> str:
    """Read a text source file inside a local checkout."""
    root = Path(repository_path).resolve()
    target = (root / relative_path).resolve()
    if root not in target.parents:
        raise ValueError("Path escapes repository root.")
    if not target.is_file():
        raise ValueError("File not found.")
    return read_text(target)[:20000]


@mcp.tool()
def read_repository_files(repository_path: str, relative_paths: list[str]) -> str:
    """Read several source files in one call, avoiding one server process per file."""
    return json.dumps(
        [
            {"path": path, "content": read_repository_file(repository_path, path)}
            for path in relative_paths
        ]
    )


@mcp.tool()
def get_repository_summary(repository_path: str) -> dict:
    """Summarize source file counts by extension."""
    counts = {}
    for p in collect_source_files(Path(repository_path)):
        counts[p.suffix.lower()] = counts.get(p.suffix.lower(), 0) + 1
    return {"source_files": sum(counts.values()), "extensions": counts}


if __name__ == "__main__":
    mcp.run()
