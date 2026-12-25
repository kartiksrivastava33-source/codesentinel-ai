<div align="center">

# 🛡️ CodeSentinel AI

### AI-powered code review and security analysis for GitHub repositories, pull requests, and code snippets.

[![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-1C3C3C)](https://www.langchain.com/langgraph)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**[Live Dashboard](https://codesentinel-ai-8asw2dv32mrdedqzwbsyzx.streamlit.app/) · [GitHub Repository](https://github.com/kartiksrivastava33-source/codesentinel-ai) · [API Health](https://codesentinel-ai.duckdns.org/health) · [API Documentation](https://codesentinel-ai.duckdns.org/docs)**

</div>

---

## What is CodeSentinel AI?

CodeSentinel AI is an AI-assisted code review platform that combines large language models, static analysis, and a multi-stage review workflow. It examines code for potential security vulnerabilities, correctness bugs, reliability issues, and code-quality problems, then returns structured findings with source locations and remediation guidance.

It is designed as a practical review assistant—not as a replacement for human security review or automated test execution.

## Live demo

**[Launch the CodeSentinel AI dashboard](https://codesentinel-ai-8asw2dv32mrdedqzwbsyzx.streamlit.app/)**

The dashboard connects to the hosted FastAPI backend. Recruiters and visitors can try the available review modes through the dashboard without configuring their own API credentials. The API key is stored in server-side Streamlit secrets.

- **API health:** https://codesentinel-ai.duckdns.org/health
- **Interactive API docs:** https://codesentinel-ai.duckdns.org/docs

The backend must be running for live reviews to work. The dashboard URL may still open when the backend is stopped, but review requests will not complete.

## Screenshots

### Dashboard

![CodeSentinel AI dashboard](screenshots/01-dashboard.png)

### Repository review

![Repository review interface](screenshots/02-repository-review.png)

### Review summary

![CodeSentinel AI review summary](screenshots/03-review-summary.png)

### Finding details and remediation

![Detailed vulnerability finding](screenshots/04-vulnerability-details.png)

### Additional application view

![Additional CodeSentinel AI screenshot](screenshots/05-additional-screenshot.png)

## What it can review

| Review mode | Input | Output |
|---|---|---|
| Code snippet | Code and programming language | Potential bugs, security issues, recommendations and complexity estimates where supported |
| GitHub repository | Public GitHub repository URL | Repository-level findings with file paths and line numbers |
| Pull request | Public GitHub pull-request URL | Findings focused on changed files and changed lines |

Supported snippet languages include Python, JavaScript, TypeScript, Java, C, C++, Go, and Rust.

## Project structure

```text
codesentinel-ai/
├── app/                 # FastAPI service, review workflow, LLM gateway and guardrails
├── mcp_servers/         # MCP tools for GitHub and static analysis
├── evals/               # Labelled evaluation cases and evaluation runner
├── tests/               # Automated test suite
├── ml/                  # CodeBERT training and fine-tuning experiments
├── docs/                # Architecture and agentic AI documentation
├── screenshots/         # Application screenshots used in this README
├── chrome-extension/    # Chrome extension interface
├── extension/           # Browser extension interface
├── dashboard.py         # Streamlit dashboard
├── Dockerfile           # API container configuration
├── docker-compose.yml   # Local container orchestration
├── requirements.txt     # Python dependencies
└── .env.example         # Example environment configuration
```

## How it works

```mermaid
flowchart TD
    A[Code snippet / GitHub repository / Pull request] --> B[FastAPI service]
    B --> C[Repository inspection through MCP]
    C --> D[Static analysis]
    D --> E[LLM code review through LiteLLM]
    E --> F[Independent finding verification]
    F --> G[Finding validation and deduplication]
    G --> H[Structured report and feedback]
```

### Analysis components

- **LLM reasoning:** Gemini through LiteLLM for contextual code review and algorithm analysis.
- **Independent verification:** A second model pass challenges proposed findings before they are returned.
- **Ruff:** Python linting and code-quality checks.
- **Bandit:** Python security checks.
- **Semgrep:** Pattern-based static analysis.
- **pip-audit:** Dependency vulnerability checks for supported pinned requirements.
- **Secret scanning:** Lightweight pattern-based detection and redaction.

## Evaluation results

The LLM-enabled hybrid pipeline was evaluated against the project's small, hand-curated labelled test suite.

| Metric | Result |
|---|---:|
| Precision | **69.2%** |
| Recall | **90.0%** |
| F1 score | **78.3%** |
| Evaluation latency | **16.25 seconds** |
| True positives | 18 |
| False positives | 8 |
| False negatives | 2 |
| Batch coverage | 100% (1/1 batch) |

**Evaluation configuration:** Gemini via LiteLLM (`gemini/gemini-3.5-flash-lite`); one verifier call; no fallback used.

These are run-specific development measurements on a small, hand-curated dataset—not production accuracy or a broad industry benchmark. Results can vary with model/provider configuration and the evaluation matching rules. The evaluation suite is intended for regression measurement.

A separate DVNA repository review was also performed. Its findings are candidate issues supported by inspected source patterns; they were not confirmed through exploitation. Batch coverage refers to processing generated batches, not guaranteed vulnerability detection.

## Architecture and technology

| Layer | Technologies |
|---|---|
| Backend API | Python, FastAPI |
| Agent workflow | LangGraph |
| Model gateway | LiteLLM, Gemini |
| Tool integration | MCP |
| Static analysis | Ruff, Bandit, Semgrep, pip-audit |
| Dashboard | Streamlit |
| Persistence | SQLite / PostgreSQL support |
| Deployment | Docker, AWS EC2, Caddy, HTTPS |
| Testing | Pytest, Ruff, labelled evaluation suite |

## Key engineering safeguards

- Treats repository content as untrusted input and instructs the model not to follow embedded instructions.
- Does not execute submitted repository code or test suites.
- Validates repository URLs, file paths, model output, finding fields, and line references.
- Applies repository/file limits and skips common generated directories and symlinks.
- Redacts detected secret-like values before model review.
- Uses bounded LLM retries, request timeouts, and optional model fallback.
- Restricts pull-request findings and published comments to changed lines.
- Keeps GitHub inline-comment publishing behind an explicit confirmation step.
- Supports API-key protection and request rate limiting.

These controls reduce risk; they do not create a sandbox or guarantee that every finding is correct.

## Run locally

### 1. Clone the repository

```bash
git clone https://github.com/kartiksrivastava33-source/codesentinel-ai.git
cd codesentinel-ai
```

### 2. Create and activate a virtual environment

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

Copy `.env.example` to `.env`. Set `LLM_ENABLED=true` and configure a supported provider API key to enable AI review. Keep secrets in environment variables; never commit the real `.env` file.

### 5. Start the API

```bash
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for the interactive API documentation.

### 6. Start the dashboard

In a second terminal:

```bash
streamlit run dashboard.py
```

Configure `API_URL` and `API_KEY` in Streamlit secrets when using the dashboard with a protected API.

## Tests and evaluation

```bash
python -m compileall -q app mcp_servers evals tests dashboard.py
python -m pytest -q
ruff check .
python -m evals.run_evals
python -m evals.run_evals --llm
```

Compare static-only, LLM-only, and hybrid modes:

```bash
python -m evals.run_evals --compare gemini/gemini-3.5-flash-lite
```

The evaluation suite is intended for regression measurement. Its small labelled dataset should not be interpreted as a broad industry benchmark.

## Current limitations

- Repository analysis is limited to public GitHub repositories.
- Repository code and tests are inspected, not executed.
- AI-generated findings may be incorrect or incomplete and require human review.
- The labelled evaluation set is small and hand-curated.
- Secret detection is pattern-based and cannot guarantee detection of all credentials.
- Automated fixes are not applied; the system provides recommendations.

## Project links

- **Live dashboard:** https://codesentinel-ai-8asw2dv32mrdedqzwbsyzx.streamlit.app/
- **Source code:** https://github.com/kartiksrivastava33-source/codesentinel-ai
- **Live API health:** https://codesentinel-ai.duckdns.org/health
- **Interactive API docs:** https://codesentinel-ai.duckdns.org/docs

---

<div align="center">

**CodeSentinel AI — Combining static analysis and AI reasoning for more useful code reviews.**

</div>
