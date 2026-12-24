# CodeSentinel AI v0.5.0 — final validation checklist

## What it supports
- Public GitHub repository review (selected source files).
- Public GitHub pull request review (changed files; line-specific findings filtered to added/modified diff lines).
- Pasted code snippets in Python, JavaScript, TypeScript, Java, C, C++, Go and Rust. This includes LeetCode-style solutions when the user pastes the code and optional problem statement.

It does not log into LeetCode, scrape its editor, submit answers, execute code, run tests, or apply fixes.

## Guardrails
- GitHub URL and branch validation.
- File count, per-file size and selected-source total size limits; common generated/vendor folders and symlinks are skipped.
- Clone timeout and post-clone checkout-size check (not a strict pre-download quota).
- Snippet size/language/null-byte validation.
- MCP repository-path containment check.
- Secret-like value redaction before model review.
- Prompt-injection-aware system instructions; repository content is treated as untrusted data.
- JSON response shape checks; finding field length, path, line, severity and confidence validation; 100-finding cap and deduplication.
- MCP timeout, LLM timeout/retries and optional model fallback.
- Optional shared API key and single-process in-memory rate limit.
- PR findings and published comments checked against changed lines.

These are risk-reduction controls, not a sandbox or complete security boundary.

## Evaluation
`python -m evals.run_evals` runs the labelled local examples through the real workflow with LLM disabled. It reports TP, FP, FN, precision, recall, F1, missed labels and a file-level false-positive rate on safe examples. `python -m evals.run_evals --llm` adds the configured model. The set is small and hand-labelled; do not claim it proves production accuracy.

## Local final checks
Run from the project root after installing `requirements.txt`:

```bash
python -m compileall -q app mcp_servers evals tests dashboard.py
python -m pytest -q
ruff check .
python -m evals.run_evals
````

Then configure `.env` and test one public repository, one PR with a known changed-line issue, one LeetCode-style pasted snippet, feedback save, and (only on a test PR you own) inline comment publishing. Verify Docker Compose separately.

## Model gateway
LiteLLM is the model-provider adapter. `LITELLM_MODEL` selects the primary provider/model; `LITELLM_FALLBACK_MODEL` is optional. The gateway uses bounded retries, a 90-second request timeout, JSON response mode, low temperature, and records model, fallback use, token usage, latency and batch counts. `LLM_ENABLED=false` means no model call is made.

## MCP tools
Repository MCP: `list_source_files`, `read_repository_file`, `read_repository_files`, `get_repository_summary`.

Analysis MCP: `run_ruff_tool`, `run_bandit_tool`, `run_semgrep_tool`, `run_dependency_audit_tool`. LangGraph invokes the listing/batch-read tools during inspection and the analysis tools during the static-analysis node. The client uses MCP stdio sessions with a 45-second tool timeout.
