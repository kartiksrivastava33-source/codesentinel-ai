import pytest

from app.schemas import SnippetReviewRequest


def test_accepts_leetcode_python_snippet():
    request = SnippetReviewRequest(code="class Solution:\n    pass", language="python")
    assert request.language == "python"


def test_rejects_null_bytes():
    with pytest.raises(ValueError):
        SnippetReviewRequest(code="bad\x00code", language="python")
