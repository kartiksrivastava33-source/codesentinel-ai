import re

import httpx

from app.config import settings


def parse_pull_request_url(url: str):
    match = re.fullmatch(
        r"https?://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/pull/([0-9]+)/?", url
    )
    if not match:
        raise ValueError("Use a public PR URL: https://github.com/owner/repo/pull/123")
    return match.group(1), match.group(2), int(match.group(3))


def fetch_pull_request(url: str):
    owner, repo, number = parse_pull_request_url(url)
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"
    api = f"https://api.github.com/repos/{owner}/{repo}/pulls/{number}"
    with httpx.Client(timeout=30, headers=headers) as client:
        response = client.get(api)
        response.raise_for_status()
        pr = response.json()
        files = []
        page = 1
        while page <= 3:
            result = client.get(api + "/files", params={"per_page": 100, "page": page})
            result.raise_for_status()
            batch = result.json()
            files.extend(batch)
            if len(batch) < 100:
                break
            page += 1
    return {
        "owner": owner,
        "repo": repo,
        "number": number,
        "repository_url": f"https://github.com/{owner}/{repo}",
        "title": pr.get("title", ""),
        "state": pr.get("state"),
        "head_sha": pr.get("head", {}).get("sha"),
        "files": [
            {
                "filename": f.get("filename"),
                "status": f.get("status"),
                "additions": f.get("additions", 0),
                "deletions": f.get("deletions", 0),
                "patch": f.get("patch", "")[:10000],
            }
            for f in files
        ],
    }


def changed_line_numbers(files: list[dict]) -> dict[str, set[int]]:
    """Return added/modified new-file line numbers from GitHub unified diff hunks."""
    result = {}
    hunk = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
    for item in files:
        filename = item.get("filename")
        patch = item.get("patch") or ""
        if not filename or not patch:
            continue
        changed = set()
        new_line = None
        for line in patch.splitlines():
            match = hunk.match(line)
            if match:
                new_line = int(match.group(1))
            elif new_line is not None:
                if line.startswith("+"):
                    changed.add(new_line)
                    new_line += 1
                elif line.startswith("-"):
                    continue
                elif line.startswith(" "):
                    new_line += 1
        result[filename] = changed
    return result


def publish_review_comments(
    owner: str, repo: str, number: int, commit_id: str, findings: list[dict]
):
    """Publish only findings that GitHub can anchor to a changed line."""
    if not settings.github_token or not settings.enable_github_comments:
        raise ValueError(
            "GitHub comment publishing is disabled. Configure GITHUB_TOKEN and ENABLE_GITHUB_COMMENTS=true."
        )
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {settings.github_token}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    url = f"https://api.github.com/repos/{owner}/{repo}/pulls/{number}/comments"
    published, skipped = 0, 0
    # Re-fetch the PR diff metadata to ensure comments target actual added/modified lines.
    changed, page = [], 1
    while page <= 3:
        pr_response = httpx.get(
            f"https://api.github.com/repos/{owner}/{repo}/pulls/{number}/files",
            headers=headers,
            params={"per_page": 100, "page": page},
            timeout=30,
        )
        pr_response.raise_for_status()
        changed.extend(pr_response.json())
        if len(pr_response.json()) < 100:
            break
        page += 1
    allowed_lines = changed_line_numbers(changed)
    with httpx.Client(timeout=30, headers=headers) as client:
        for finding in findings:
            path, line = finding.get("file_path"), finding.get("line")
            if not path or not line or int(line) not in allowed_lines.get(path, set()):
                skipped += 1
                continue
            body = f"**CodeSentinel AI · {finding.get('severity', 'medium').upper()}**\n\n{finding.get('description', '')}\n\n**Suggested action:** {finding.get('recommendation') or 'Review this code.'}\n\nConfidence: {finding.get('confidence', 0.0):.0%}"
            payload = {
                "body": body[:6000],
                "commit_id": commit_id,
                "path": path,
                "line": int(line),
                "side": "RIGHT",
            }
            response = client.post(url, json=payload)
            if response.status_code in (201,):
                published += 1
            elif response.status_code in (422,):
                skipped += 1
            else:
                response.raise_for_status()
    return {"published": published, "skipped": skipped}
