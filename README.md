# 🛡️ CodeSentinel AI

**An AI-powered code review assistant for LeetCode solutions and GitHub repositories.**

CodeSentinel AI combines static analysis, Large Language Models (LLMs), and multi-agent workflows to identify potential bugs, security issues, and code-quality problems.

**Tech Stack:** Python · C++ · FastAPI · LangGraph · MCP · LiteLLM · Gemini · Ruff · Bandit · Semgrep · Chrome Extension

## Overview

CodeSentinel AI is a Chrome extension backed by a FastAPI service. It reviews pasted coding solutions and public GitHub repositories using static analyzers and optional AI-powered reasoning.

The system combines deterministic analysis with LLM-based review to identify issues, explain their impact, and recommend corrections.

## Key Features

### LeetCode Code Review
- Review pasted coding solutions directly through the Chrome extension.
- Supports Python, JavaScript, TypeScript, Java, C, C++, Go and Rust.
- Identifies algorithmic bugs, incorrect logic and potential edge cases.
- Provides time and auxiliary space complexity estimates.
- Returns structured findings with severity, evidence and recommendations.

### GitHub Repository Analysis
- Analyze public GitHub repositories.
- Inspect source files and identify potential code-quality and security issues.
- Review repository structure and dependency manifests.
- Generate structured reports with file paths and line numbers.

### AI-Powered Analysis
- LangGraph-based review workflow.
- LiteLLM gateway for model integration.
- Gemini-powered algorithm and code reasoning.
- Independent verification stage to challenge proposed findings.
- Bounded retries, timeouts and optional fallback model.

### Static Analysis
- **Ruff:** Python linting and common defects.
- **Bandit:** Python security analysis.
- **Semgrep:** Pattern-based static analysis.
- **pip-audit:** Python dependency vulnerability checks.
- Lightweight secret-pattern detection and redaction.

## Architecture

```mermaid
flowchart TD
    U[Chrome Extension] --> API[FastAPI Backend]
    API --> G[LangGraph Workflow]
    G --> R[Repository Inspection]
    G --> S[Static Analysis]
    G --> L[Optional LLM Review]
    L --> V[Finding Verification]
    R --> M[MCP Tools]
    S --> M
    V --> O[Structured Review Report]
    O --> API
    API --> U
```

## Technology Stack

| Component | Technology |
|---|---|
| Browser interface | Chrome Extension |
| Backend | FastAPI |
| Agent orchestration | LangGraph |
| Tool integration | MCP |
| Model gateway | LiteLLM |
| AI model | Gemini |
| Static analysis | Ruff, Bandit, Semgrep |
| Dependency auditing | pip-audit |
| Database | SQLite / PostgreSQL support |
| Testing | Pytest |

## Project Structure

```text
CodeSentinel_AI/
├── app/
├── chrome-extension/ # LeetCode review  extension
├── extension/           # GitHub repository/PR review extension
├── mcp_servers/
├── ml/
├── evals/
├── tests/
├── docs/
├── .github/
├── dashboard.py
├── requirements.txt
├── pyproject.toml
├── Dockerfile
├── docker-compose.yml
└── README.md
```

*The tree above describes the main components; optional project files may vary.*

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/kartiksrivastava33-source/codesentinel-ai.git
cd codesentinel-ai
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Windows:

```powershell
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file using `.env.example`.

Configure your Gemini API key and model settings if AI-powered review is enabled.

### 5. Start the backend

```bash
uvicorn app.main:app --reload
```

API documentation:

`http://127.0.0.1:8000/docs`

### 6. Load the Chrome extension

1. Open `chrome://extensions`.
2. Enable Developer mode.
3. Select **Load unpacked**.
4. Select the project's `extension/` directory.
5. Start the backend and open a supported coding or GitHub page.
6. For LeetCode review, repeat the Load unpacked process and select
   the project's chrome-extension/ directory.
## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/reviews/snippet` | Review a code snippet |
| POST | `/reviews` | Review a GitHub repository or supported review target |
| GET | `/reviews/{review_id}` | Retrieve a review report |
| POST | `/reviews/{review_id}/feedback` | Submit finding feedback |
| GET | `/health` | Backend health check |

## Testing

The backend automated test suite currently contains:

- **31 passing tests**
- **0 failing tests**
- **48% measured statement coverage**

Run the tests:

```bash
python -m pytest -v
```

Generate a coverage report:

```bash
python -m pytest --cov=app --cov-report=term-missing
```

## Security and Guardrails

- Validates GitHub repository URLs and input parameters.
- Does not execute untrusted repository code.
- Applies repository scanning limits and skips symlinks.
- Redacts detected secret-like values before LLM review.
- Validates model-generated findings and file paths.
- Uses bounded LLM retries and request timeouts.
- Restricts PR findings to changed lines when PR review is used.
- Supports optional API-key protection and request rate limiting.

## Limitations

- Repository analysis currently targets public GitHub repositories.
- AI-generated findings and complexity estimates require human verification.
- Static analyzers can produce context-dependent warnings and false positives.
- Secret detection is pattern-based and cannot guarantee detection of all credentials.
- No repository code or test suites are automatically executed.
- The current implementation is intended as a local development and demonstration project, not a hardened internet-facing security service.

## Future Scope

- Improve contextual false-positive reduction.
- Expand automated test coverage.
- Add stronger repository-level evaluation.
- Improve review history and reporting.
- Expand language-specific analysis capabilities.

---

## Project Status
CodeSentinel AI v1.0 — Initial release.

**CodeSentinel AI — Combining static analysis and AI reasoning to make code review more accessible.**