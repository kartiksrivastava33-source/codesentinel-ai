from app.guardrails import clean_finding, validate_branch


def test_valid_finding_is_kept():
    row = clean_finding(
        {
            "title": "Possible bug",
            "description": "Evidence-backed issue",
            "file_path": "src/main.py",
            "line": 4,
            "severity": "high",
        }
    )
    assert row["file_path"] == "src/main.py"
    assert row["line"] == 4


def test_path_traversal_is_rejected():
    assert (
        clean_finding(
            {"title": "Bad path", "description": "Outside repo", "file_path": "../secret.txt"}
        )
        is None
    )


def test_invalid_line_is_rejected():
    assert (
        clean_finding(
            {"title": "Bad line", "description": "Invalid", "file_path": "main.py", "line": 0}
        )
        is None
    )


def test_branch_validation():
    validate_branch("feature/new-check")
    try:
        validate_branch("../bad")
        raise AssertionError("Expected invalid branch to fail")
    except ValueError:
        pass


def test_changed_line_parser_tracks_added_lines():
    from app.github import changed_line_numbers

    files = [{"filename": "solution.py", "patch": "@@ -1,2 +1,3 @@\n old\n+new\n old2"}]
    assert changed_line_numbers(files)["solution.py"] == {2}


def test_windows_absolute_path_is_rejected():
    assert (
        clean_finding({"title": "Bad", "description": "Bad path", "file_path": "C:/secret.txt"})
        is None
    )
