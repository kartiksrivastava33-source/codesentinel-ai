from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator


class ReviewRequest(BaseModel):
    repository_url: HttpUrl | None = None
    pull_request_url: HttpUrl | None = None
    branch: str | None = None

    @model_validator(mode="after")
    def require_one_target(self):
        if bool(self.repository_url) == bool(self.pull_request_url):
            raise ValueError("Provide exactly one of repository_url or pull_request_url.")
        return self


class SnippetReviewRequest(BaseModel):
    code: str = Field(min_length=1, max_length=50000)
    language: Literal["python", "javascript", "typescript", "java", "cpp", "c", "go", "rust"] = (
        "python"
    )
    problem_context: str = Field(default="", max_length=2000)

    @model_validator(mode="after")
    def validate_code(self):
        if "\x00" in self.code:
            raise ValueError("Code must not contain null bytes.")
        if not self.code.strip():
            raise ValueError("Code cannot be empty.")
        return self


class Finding(BaseModel):
    title: str
    description: str
    severity: Literal["critical", "high", "medium", "low", "info"] = "medium"
    category: str = "quality"
    file_path: str | None = None
    line: int | None = None
    source: str = "agent"
    evidence: str | None = None
    recommendation: str | None = None
    confidence: float = Field(default=0.7, ge=0, le=1)


class FindingFeedback(BaseModel):
    finding_index: int = Field(ge=0)
    decision: Literal["accepted", "dismissed", "needs_review"]
    note: str = Field(default="", max_length=1000)


class PublishReviewRequest(BaseModel):
    confirm: bool = False
