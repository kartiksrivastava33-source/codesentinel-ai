"""Split large files at function and class boundaries, keeping real line numbers."""

import ast


def split_source(path: str, content: str, limit: int) -> list[str]:
    lines = content.splitlines()
    numbered = [f"{n}: {line}" for n, line in enumerate(lines, 1)]
    starts = set()
    if path.endswith(".py"):
        try:
            for node in ast.walk(ast.parse(content)):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    first = min([node.lineno, *(d.lineno for d in node.decorator_list)])
                    starts.add(first - 1)
        except (SyntaxError, ValueError):
            pass
    chunks, begin = [], 0
    while begin < len(numbered):
        end, size = begin, 0
        while end < len(numbered) and size + len(numbered[end]) + 1 <= limit:
            size += len(numbered[end]) + 1
            end += 1
        if end == begin:  # one line longer than the limit
            chunks.append(numbered[begin][:limit])
            begin += 1
            continue
        if end < len(numbered):
            end = max((s for s in starts if begin < s <= end), default=end)
        chunks.append("\n".join(numbered[begin:end]))
        begin = end
    return chunks
