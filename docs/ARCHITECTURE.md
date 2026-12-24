# Architecture and safety

Review lifecycle: FastAPI validates a single GitHub repository or PR URL; the repository layer shallow-clones the public repo; PR mode fetches the PR head ref; LangGraph uses MCP stdio ClientSession calls to enumerate/read source and invoke static analyzers; optional LLM analysis uses LiteLLM; findings are normalized and validated; report is persisted; checkout is deleted.

MCP tools are invoked from the graph through `app/mcp_client.py`, not merely declared. The servers are `mcp_servers.github_server` and `mcp_servers.analysis_server`.

Trust boundaries: repository files are untrusted data. The LLM prompt says not to follow embedded instructions. The application never executes repository code, tests, build scripts or package hooks. GitHub URLs are host/path validated. Clone duration, source file count, per-file size and aggregate source size are bounded. Production deployments should isolate review workers and enforce CPU, memory and outbound-network limits.

Gateway: LiteLLM provides provider abstraction, retries, optional fallback, token usage and latency metadata. No exact USD cost is claimed because pricing changes frequently.

Evaluation: labelled files run through the full graph and are scored by file and line. The set is small and serves as a baseline.
