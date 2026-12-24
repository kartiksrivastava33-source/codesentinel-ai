from app.chunking import split_source
from app.github import changed_line_numbers


def test_chunks_break_at_functions_and_keep_line_numbers():
    code = "def a():\n    return 1\n\n\ndef b():\n    return 2\n"
    chunks = split_source("x.py", code, 45)
    assert chunks[1].startswith("5: def b()")


def test_added_line_starting_with_plus_is_counted():
    files = [{"filename": "a", "patch": "@@ -1 +1,2 @@\n+++i;\n+x"}]
    assert changed_line_numbers(files)["a"] == {1, 2}
