"""Score the reviewer on QuixBugs: 40 real one-line algorithm bugs plus the corrected programs.

    git clone https://github.com/jkoppel/QuixBugs
    python -m evals.quixbugs QuixBugs gemini/MODEL_NAME

Comments and docstrings are removed so they cannot reveal the answer.
"""

import ast
import difflib
import sys
import tempfile
from pathlib import Path

from app.config import settings
from app.review_graph import review_graph
from evals.run_evals import score


def normalize(source):
    tree = ast.parse(source)
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list):
            node.body = [
                n
                for n in body
                if not (
                    isinstance(n, ast.Expr)
                    and isinstance(n.value, ast.Constant)
                    and isinstance(n.value.value, str)
                )
            ] or [ast.Pass()]
    return ast.unparse(tree).splitlines()


def buggy_lines(buggy, fixed):
    ops = difflib.SequenceMatcher(None, buggy, fixed, autojunk=False).get_opcodes()
    lines = set()
    for tag, start, end, _, _ in ops:
        if tag != "equal":
            lines.update(range(start + 1, max(end, start + 1) + 1))
    return sorted(lines)[:1]  # each program has one bug


def cases(root):
    for path in sorted(Path(root, "python_programs").glob("*.py")):
        fixed = Path(root, "correct_python_programs", path.name)
        if path.stem.endswith("_test") or path.stem == "node" or not fixed.is_file():
            continue
        bad, good = normalize(path.read_text()), normalize(fixed.read_text())
        yield path.stem, bad, good, buggy_lines(bad, good)


def run(root, mode, model, verify=True):
    settings.llm_enabled = mode != "static"
    settings.litellm_model, settings.litellm_fallback_model = model, ""
    settings.verify_findings = verify
    findings, labels, tokens = [], {}, 0
    for name, bad, good, lines in cases(root):
        # One program per review, so the other version is never visible to the model.
        for kind, code, expected in (("bug", bad, lines), ("ok", good, [])):
            key = f"{kind}_{name}.py"
            labels[key] = expected
            with tempfile.TemporaryDirectory() as tmp:
                Path(tmp, key).write_text("\n".join(code) + "\n")
                state = review_graph.invoke(
                    {"repo_path": tmp, "changed_files": [], "skip_static": mode == "llm"}
                )
            if state.get("error"):
                raise SystemExit(f"{key}: {state['error']}")
            findings += state["findings"]
            usage = state.get("gateway", {})
            tokens += usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0)
    return score(labels, findings), tokens


if __name__ == "__main__":
    root, model = sys.argv[1], (sys.argv[2:] or [None])[0]
    setups = [("static", "static", False)]
    if model:
        setups += [
            ("LLM only", "llm", True),
            ("hybrid, no verifier", "hybrid", False),
            ("hybrid + verifier", "hybrid", True),
        ]
    print(
        "| Setup | Precision | Recall | F1 | False-positive files | Tokens |\n|---|---|---|---|---|---|"
    )
    for label, mode, verify in setups:
        r, tokens = run(root, mode, model or settings.litellm_model, verify)
        print(
            f"| {label} | {r['precision']} | {r['recall']} | {r['f1']} "
            f"| {r['false_positive_rate']} | {tokens} |",
            flush=True,
        )
