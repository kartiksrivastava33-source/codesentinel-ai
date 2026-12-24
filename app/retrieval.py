"""Find definitions in other files that a batch of code calls, so the model sees their bodies."""

import ast
import re


def related_definitions(batch: str, file_summaries: list[dict], limit: int = 6000) -> str:
    called = set(re.findall(r"\b([A-Za-z_]\w{2,})\s*\(", batch))
    found, size = [], 0
    for item in file_summaries:
        if not item["path"].endswith(".py") or f"### {item['path']}\n" in batch:
            continue
        try:
            tree = ast.parse(item["content"])
        except (SyntaxError, ValueError):
            continue
        for node in tree.body:
            if getattr(node, "name", None) in called:
                text = f"# from {item['path']}\n{ast.get_source_segment(item['content'], node)}"
                if size + len(text) <= limit:
                    found.append(text)
                    size += len(text)
    return "\n\n".join(found)
