from pathlib import Path

from app.analyzers import redact
from app.llm_gateway import make_batches
from app.review_graph import review_graph
from evals.run_evals import score


def test_pipeline_end_to_end(tmp_path: Path):
    (tmp_path / "bad.py").write_text('import os\nAPI_KEY = "abcd1234efgh5678ijkl"\n')

    state = review_graph.invoke({"repo_path": str(tmp_path), "changed_files": []})

    sources = {finding["source"] for finding in state["findings"]}
    assert {"ruff", "secret-scan"} <= sources
    assert all(finding["file_path"] == "bad.py" for finding in state["findings"])
    assert "abcd1234" not in str(state["findings"]) + str(state["file_summaries"])


def test_redact_keeps_the_variable_name():
    assert redact('password = "hunter2hunter2"') == 'password = "[REDACTED]"'


def test_batches_number_lines_and_keep_the_diff():
    batches = make_batches(
        [{"path": "a.py", "content": "x = 1"}], [{"filename": "a.py", "patch": "+x = 1"}]
    )
    assert "1: x = 1" in batches[0] and "+x = 1" in batches[0]


def test_score_counts_hits_misses_and_false_positives():
    result = score(
        {"a.py": [2], "b.py": [1]},
        [{"file_path": "a.py", "line": 2}, {"file_path": "a.py", "line": 9}],
    )
    assert (result["tp"], result["fp"], result["fn"]) == (1, 1, 1)
