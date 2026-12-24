import pytest

from app.repository import normalize_github_url


def test_normalize_repo():
    assert (
        normalize_github_url("https://github.com/pallets/flask")
        == "https://github.com/pallets/flask.git"
    )


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/pallets",
        "https://example.com/a/b",
        "file:///tmp/repo",
        "https://github.com/a/b/issues",
    ],
)
def test_reject_bad_urls(url):
    with pytest.raises(ValueError):
        normalize_github_url(url)
