"""Run labelled files through the real review pipeline and score the findings.

    python -m evals.run_evals          # static analyzers only
    python -m evals.run_evals --llm    # static analyzers plus the configured model

A finding is correct when it is within one line of a labelled bug. Cases are stored
as .txt so the intentionally bad code is not linted as part of this project.
"""

import argparse
import json
import shutil
import tempfile
from pathlib import Path

from app.config import settings
from app.review_graph import review_graph

HERE = Path(__file__).parent


def score(labels, findings):
    """One labelled bug counts once; every finding away from a labelled bug is a false positive."""
    found, false_positives = set(), set()
    for row in findings:
        name, line = row.get("file_path"), row.get("line")
        hit = next((n for n in labels.get(name, []) if line and abs(line - n) <= 1), None)
        if hit is None:
            false_positives.add((name, line))
        else:
            found.add((name, hit))
    total = sum(len(lines) for lines in labels.values())
    tp, fp = len(found), len(false_positives)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / total if total else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    missed = sorted(n for n, lines in labels.items() for i in lines if (n, i) not in found)
    negative_files = {name for name, lines in labels.items() if not lines}
    flagged_negative_files = {name for name, line in false_positives if name in negative_files}
    false_positive_rate = (
        len(flagged_negative_files) / len(negative_files) if negative_files else 0.0
    )
    return {
        "tp": tp,
        "fp": fp,
        "fn": total - tp,
        "negative_files": len(negative_files),
        "false_positive_files": len(flagged_negative_files),
        "false_positive_rate": round(false_positive_rate, 3),
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "missed": missed,
    }


def run(mode="static", model=None):
    settings.llm_enabled = mode != "static"
    settings.litellm_model = model or settings.litellm_model
    settings.litellm_fallback_model = ""  # never mix models inside one measurement
    labels = json.loads((HERE / "labels.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        for name in labels:
            shutil.copy(HERE / "cases" / f"{name}.txt", Path(tmp) / name)
        state = review_graph.invoke(
            {"repo_path": tmp, "changed_files": [], "skip_static": mode == "llm"}
        )
        print("\nALL FINDINGS:")
        for finding in state.get("findings", []):
            print(json.dumps(finding, indent=2))
    if state.get("error"):
        raise SystemExit(f"LLM review failed: {state['error']}")
    result = score(labels, state["findings"])
    print("\nALL FINDINGS:")
    for finding in state["findings"]:
        print(json.dumps(finding, indent=2))
    result["tools_run"] = state["tools_run"]
    result["gateway"] = state.get("gateway", {})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--compare",
        nargs="*",
        metavar="MODEL",
        help="table of static, then LLM-only and hybrid for each model",
    )
    parser.add_argument("--llm", action="store_true")
    args = parser.parse_args()
    if args.compare is None:
        print(json.dumps(run("hybrid" if args.llm else "static"), indent=2))
    else:
        models = args.compare or [settings.litellm_model]
        print("| Setup | Precision | Recall | F1 | Seconds | Tokens |\n|---|---|---|---|---|---|")
        for mode, model in [("static", None)] + [(m, n) for n in models for m in ("llm", "hybrid")]:
            r, g = run(mode, model), {}
            g = r["gateway"]
            tokens = g.get("prompt_tokens", 0) + g.get("completion_tokens", 0)
            print(
                f"| {mode} {model or ''} | {r['precision']} | {r['recall']} | {r['f1']} "
                f"| {g.get('latency_seconds', 0)} | {tokens} |"
            )
