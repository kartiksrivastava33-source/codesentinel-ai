# Agentic AI design and feature coverage

CodeSentinel uses a deliberately small, predictable workflow instead of a complicated multi-agent swarm.

## Implemented in this moderate edition

1. **Repository understanding:** MCP tools list and read source files. PR reviews narrow the LLM review context to changed source files and include GitHub patch metadata.
2. **Analysis:** Ruff, Bandit, Semgrep (when installed), `pip-audit` (when installed), and a lightweight credential-pattern scan.
3. **Agent orchestration:** LangGraph connects inspection, analysis, optional LLM review and finding validation.
4. **LLM gateway:** LiteLLM supports provider configuration, bounded retries, optional fallback, and basic token/latency metadata.
5. **MCP:** separate repository and analysis stdio servers expose explicit tools. Calls have timeouts.
6. **Guardrails:** validates branch names and finding shape, limits output, rejects unsafe paths, and treats repository text as untrusted prompt input.
7. **Human review:** users can accept, dismiss or flag findings; decisions are persisted for audit.
8. **GitHub integration:** reads public PR metadata and can optionally publish inline comments after explicit confirmation. Comment publishing is disabled by default.
9. **Operations:** SQLite/PostgreSQL persistence, optional API-key gate, simple in-memory rate limiting, Docker, CI and structured JSON logs.
10. **Evaluation:** small labelled end-to-end set with precision/recall/F1 reporting.

## Kept intentionally simple

- Test suites are detected, but repository code is never executed. The report gives safe manual test guidance.
- Fixes are recommendations, not automatically applied patches.
- Human feedback is stored; it does not silently train or alter the model.
- API-key auth is a shared key, not full RBAC or multi-tenancy.
- Logs are structured JSON, not a full distributed tracing stack.

## Before a real production deployment

Add isolated disposable workers, sandboxed test execution, GitHub App installation and webhook signature verification, organization/user RBAC, distributed rate limiting and job queues, richer dependency/SBOM scanning, human-labelled evaluation datasets, OpenTelemetry/LangSmith tracing, and audited patch generation/verification. These are documented extension points rather than hidden claims about the current implementation.


## Code snippet and coding-platform support

The `/reviews/snippet` endpoint and dashboard Code snippet mode accept pasted Python, JavaScript, TypeScript, Java, C, C++, Go and Rust. This supports LeetCode-style function/class submissions when the user pastes the code and optionally supplies the problem statement. The application does not scrape LeetCode pages, access accounts, submit answers, or execute the snippet.
