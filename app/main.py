import secrets
from collections import defaultdict, deque
from time import time

from fastapi import FastAPI, HTTPException, Request

from app.config import settings
from app.database import init_db
from app.github import publish_review_comments
from app.guardrails import validate_branch
from app.schemas import FindingFeedback, PublishReviewRequest, ReviewRequest, SnippetReviewRequest
from app.service import add_finding_feedback, get_review, run_review, run_snippet_review

app = FastAPI(
    title=settings.app_name,
    version="0.5.0",
    description="Agentic code review for public GitHub repositories and pull requests.",
)

_request_times = defaultdict(deque)


@app.middleware("http")
async def protect_api(request: Request, call_next):
    if request.url.path not in {"/health", "/docs", "/openapi.json", "/redoc"}:
        if not settings.api_key or not secrets.compare_digest(
            request.headers.get("X-API-Key", ""), settings.api_key
        ):
            from fastapi.responses import JSONResponse

            return JSONResponse(
                status_code=401, content={"detail": "A valid X-API-Key is required."}
            )
        now = time()
        client = request.client.host if request.client else "unknown"
        history = _request_times[client]
        while history and now - history[0] > 60:
            history.popleft()
        if len(history) >= settings.requests_per_minute:
            from fastapi.responses import JSONResponse

            return JSONResponse(
                status_code=429, content={"detail": "Rate limit exceeded. Try again shortly."}
            )
        history.append(now)
    return await call_next(request)


@app.on_event("startup")
def startup():
    init_db()


@app.get("/health")
def health():
    return {"status": "ok", "service": settings.app_name}


@app.post("/reviews")
def create_review(request: ReviewRequest):
    try:
        validate_branch(request.branch)
        report = run_review(
            repository_url=str(request.repository_url) if request.repository_url else None,
            pull_request_url=str(request.pull_request_url) if request.pull_request_url else None,
            branch=request.branch,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if report["status"] == "failed":
        raise HTTPException(status_code=400, detail=report["summary"])
    return report


@app.post("/reviews/snippet")
def create_snippet_review(request: SnippetReviewRequest):
    try:
        return run_snippet_review(request.code, request.language, request.problem_context)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/reviews/{review_id}")
def read_review(review_id: str):
    report = get_review(review_id)
    if not report:
        raise HTTPException(status_code=404, detail="Review not found")
    return report


@app.post("/reviews/{review_id}/feedback")
def submit_feedback(review_id: str, feedback: FindingFeedback):
    try:
        report = add_finding_feedback(
            review_id, feedback.finding_index, feedback.decision, feedback.note
        )
    except IndexError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not report:
        raise HTTPException(status_code=404, detail="Review not found")
    return report


@app.post("/reviews/{review_id}/publish-comments")
def publish_comments(review_id: str, request: PublishReviewRequest):
    if not request.confirm:
        raise HTTPException(
            status_code=400, detail="Set confirm=true to publish comments to GitHub."
        )
    report = get_review(review_id)
    if not report:
        raise HTTPException(status_code=404, detail="Review not found")
    if not report.get("pull_request"):
        raise HTTPException(
            status_code=400, detail="GitHub comments are available only for pull request reviews."
        )
    pr = report["pull_request"]
    try:
        result = publish_review_comments(
            pr["owner"], pr["repo"], pr["number"], pr["head_sha"], report.get("findings", [])
        )
        return {"review_id": review_id, **result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(exc)[:250]}") from exc
