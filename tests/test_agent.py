from app.retrieval import related_definitions
from app.verifier import verify
from evals.quixbugs import buggy_lines


def test_retrieval_finds_called_function_in_another_file():
    files = [{"path": "util.py", "content": "def clean(x):\n    return x\n"}]
    assert "def clean" in related_definitions("### main.py\n1: clean(data)", files)


def test_verifier_drops_unsupported_findings():
    rows = [{"title": "real"}, {"title": "made up"}]
    assert verify(rows, "code", lambda content, system: ([0],)) == rows[:1]


def test_buggy_line_comes_from_the_diff():
    assert buggy_lines(["a", "b", "c"], ["a", "B", "c"]) == [2]
