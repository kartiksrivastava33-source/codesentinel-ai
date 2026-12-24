import pytest

from app.github import parse_pull_request_url


def test_parse_pr():
    assert parse_pull_request_url("https://github.com/pallets/flask/pull/12") == (
        "pallets",
        "flask",
        12,
    )


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/a/b/issues/12",
        "https://example.com/a/b/pull/2",
        "https://github.com/a/b/pull/x",
    ],
)
def test_reject_pr_url(url):
    with pytest.raises(ValueError):
        parse_pull_request_url(url)


def test_changed_line_numbers_only_tracks_added_lines():
    from app.github import changed_line_numbers

    patch = "@@ -4,2 +4,3 @@\n context\n-removed\n+added\n context"
    assert changed_line_numbers([{"filename": "src/a.py", "patch": patch}]) == {"src/a.py": {5}}
