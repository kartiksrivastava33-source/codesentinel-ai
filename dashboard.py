import json
import os

import pandas as pd
import requests
import streamlit as st

ICONS = {"critical": "🟣", "high": "🔴", "medium": "🟠", "low": "🟡", "info": "🔵"}

st.set_page_config(page_title="CodeSentinel AI", page_icon="🛡️", layout="wide")
st.title("🛡️ CodeSentinel AI")
st.caption("Static analysis and LLM review for GitHub repositories and pull requests")

with st.sidebar:
    api = st.text_input("API URL", os.getenv("API_URL", "http://127.0.0.1:8000"))
    key = st.text_input("API key (optional)", type="password")
headers = {"X-API-Key": key} if key else {}


def post(path, body, timeout=60):
    response = requests.post(f"{api}{path}", json=body, headers=headers, timeout=timeout)
    response.raise_for_status()
    return response.json()


mode = st.radio("Target", ["Repository", "Pull request", "Code snippet"], horizontal=True)
with st.form("review"):
    if mode == "Code snippet":
        language = st.selectbox(
            "Language", ["python", "javascript", "typescript", "java", "cpp", "c", "go", "rust"]
        )
        snippet = st.text_area("Paste code (LeetCode / coding question)", height=240)
        context = st.text_input("Problem description (optional)")
        target, branch = "", ""
    else:
        example = "https://github.com/owner/repo" + ("" if mode == "Repository" else "/pull/123")
        target = st.text_input("Public GitHub URL", placeholder=example)
        branch = st.text_input("Branch (optional)") if mode == "Repository" else ""
    submitted = st.form_submit_button("Review code", type="primary")

if submitted:
    if mode == "Code snippet":
        body = {"code": snippet, "language": language, "problem_context": context}
        endpoint = "/reviews/snippet"
    else:
        field = "repository_url" if mode == "Repository" else "pull_request_url"
        body = {field: target, **({"branch": branch} if branch else {})}
        endpoint = "/reviews"
    with st.spinner("Cloning, analyzing and reviewing..."):
        try:
            st.session_state["report"] = post(endpoint, body, timeout=600)
        except requests.RequestException as exc:
            st.session_state.pop("report", None)
            st.error(f"Review failed: {exc}")

report = st.session_state.get("report")
if not report:
    st.info("Paste a public GitHub URL to start. Repository code is never executed.")
    st.stop()

findings = report["findings"]
counts = {level: sum(f["severity"] == level for f in findings) for level in ICONS}
columns = st.columns(4)
columns[0].metric("Files scanned", report["files_scanned"])
columns[1].metric("Findings", len(findings))
columns[2].metric("Critical + high", counts["critical"] + counts["high"])
columns[3].metric(
    "LLM tokens",
    sum(report.get("gateway", {}).get(k, 0) for k in ("prompt_tokens", "completion_tokens")),
)
st.write(report["summary"])

overview, details, run = st.tabs(["Overview", "Findings", "Run details"])
with overview:
    if findings:
        left, right = st.columns(2)
        left.subheader("By severity")
        left.bar_chart(pd.Series(counts, name="findings"))
        right.subheader("By source")
        right.bar_chart(pd.Series([f["source"] for f in findings]).value_counts())
    else:
        (st.warning if report["status"] == "partial" else st.success)(
            "No findings. This does not prove the code is secure."
        )
    st.download_button(
        "Download report (JSON)",
        json.dumps(report, indent=2),
        "codesentinel-report.json",
        "application/json",
    )

with details:
    levels = st.multiselect("Severity", list(ICONS), default=list(ICONS))
    for index, item in enumerate(findings):
        if item["severity"] not in levels:
            continue
        where = f"{item.get('file_path') or 'project'}:{item.get('line') or '-'}"
        with st.expander(f"{ICONS[item['severity']]} {item['title']}  ({where})"):
            st.text(item["description"])
            if item.get("evidence"):
                st.code(item["evidence"])
            if item.get("recommendation"):
                st.info(item["recommendation"])
            st.caption(f"Source: {item['source']} · confidence {item['confidence']:.0%}")
            accept, dismiss = st.columns(2)
            for column, label, decision in (
                (accept, "Accept", "accepted"),
                (dismiss, "Dismiss", "dismissed"),
            ):
                if column.button(label, key=f"{decision}{index}"):
                    try:
                        post(
                            f"/reviews/{report['review_id']}/feedback",
                            {"finding_index": index, "decision": decision},
                        )
                        st.toast("Feedback saved")
                    except requests.RequestException as exc:
                        st.error(f"Could not save feedback: {exc}")
            if st.button("Needs review", key=f"needs_review{index}"):
                try:
                    post(
                        f"/reviews/{report['review_id']}/feedback",
                        {"finding_index": index, "decision": "needs_review"},
                    )
                    st.toast("Marked for another look")
                except requests.RequestException as exc:
                    st.error(f"Could not save feedback: {exc}")

with run:
    st.write("**Tools:**", ", ".join(report["tools_run"]) or "none")
    st.json(report.get("gateway", {}))
    if report.get("pull_request"):
        agreed = st.checkbox("I understand this posts comments on the real pull request")
        if st.button("Publish inline comments", disabled=not agreed):
            try:
                st.success(
                    post(f"/reviews/{report['review_id']}/publish-comments", {"confirm": True})
                )
            except requests.RequestException as exc:
                st.error(f"Could not publish: {exc}")
