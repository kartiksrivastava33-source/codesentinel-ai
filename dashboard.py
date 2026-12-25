
import json

import pandas as pd
import requests
import streamlit as st

ICONS = {
    "critical": "🟣",
    "high": "🔴",
    "medium": "🟠",
    "low": "🟡",
    "info": "🔵",
}

st.set_page_config(
    page_title="CodeSentinel AI",
    page_icon="🛡️",
    layout="wide",
)

# Automatically load credentials from Streamlit Secrets
try:
    API_URL = st.secrets["API_URL"].rstrip("/")
    API_KEY = st.secrets["API_KEY"].strip()

    if not API_URL or not API_KEY:
        raise ValueError("Missing configuration")

except Exception:
    st.error(
        "Backend configuration is missing. "
        "Please contact the project owner."
    )
    st.stop()

HEADERS = {
    "X-API-Key": API_KEY
}


def post(path, body, timeout=600):
    response = requests.post(
        f"{API_URL}{path}",
        json=body,
        headers=HEADERS,
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()


st.title("🛡️ CodeSentinel AI")

st.caption(
    "AI-powered code security analysis and review "
    "for GitHub repositories, pull requests and code snippets."
)

st.info(
    "Paste Python or other supported code, or provide a public "
    "GitHub repository or pull request URL to begin."
)

# Review selection
mode = st.radio(
    "What would you like to review?",
    ["Code snippet", "Repository", "Pull request"],
    horizontal=True,
)

with st.form("review"):

    if mode == "Code snippet":

        language = st.selectbox(
            "Programming language",
            ["python", "javascript", "typescript", "java",
             "cpp", "c", "go", "rust"],
        )

        snippet = st.text_area(
            "Paste your code",
            height=260,
            placeholder="Paste your code here...",
        )

        context = st.text_input(
            "Problem description (optional)"
        )

        target = ""
        branch = ""

    else:

        example = (
            "https://github.com/owner/repo"
            if mode == "Repository"
            else "https://github.com/owner/repo/pull/123"
        )

        target = st.text_input(
            "Public GitHub URL",
            placeholder=example,
        )

        branch = (
            st.text_input("Branch (optional)")
            if mode == "Repository"
            else ""
        )

        snippet = ""
        context = ""
        language = ""

    submitted = st.form_submit_button(
        "🔍 Review code",
        type="primary",
        use_container_width=True,
    )

# Submit review
if submitted:

    if mode == "Code snippet":

        if not snippet.strip():
            st.warning("Please paste some code first.")
            st.stop()

        body = {
            "code": snippet,
            "language": language,
            "problem_context": context,
        }

        endpoint = "/reviews/snippet"

    else:

        if not target.strip():
            st.warning("Please enter a GitHub URL.")
            st.stop()

        field = (
            "repository_url"
            if mode == "Repository"
            else "pull_request_url"
        )

        body = {
            field: target.strip(),
            **({"branch": branch} if branch else {}),
        }

        endpoint = "/reviews"

    with st.spinner(
        "Analyzing code... This may take a few minutes."
    ):

        try:
            report = post(endpoint, body)
            st.session_state["report"] = report

        except requests.HTTPError as exc:

            st.session_state.pop("report", None)

            status = exc.response.status_code

            if status == 401:
                st.error(
                    "Backend authentication failed. "
                    "Please check the project configuration."
                )
            elif status == 429:
                st.error("Request limit reached. Please try again later.")
            elif status == 422:
                st.error("Invalid request. Please check your input.")
            else:
                st.error(f"Review failed. HTTP status: {status}")

        except requests.RequestException:
            st.session_state.pop("report", None)
            st.error(
                "Could not connect to the review server. "
                "Please try again later."
            )

# Display report
report = st.session_state.get("report")

if not report:
    st.stop()

findings = report["findings"]

counts = {
    level: sum(
        finding["severity"] == level
        for finding in findings
    )
    for level in ICONS
}

st.divider()
st.subheader("Review results")

columns = st.columns(4)

columns[0].metric("Files scanned", report["files_scanned"])
columns[1].metric("Total findings", len(findings))
columns[2].metric(
    "Critical + High",
    counts["critical"] + counts["high"],
)
columns[3].metric(
    "LLM tokens",
    sum(
        report.get("gateway", {}).get(key, 0)
        for key in ("prompt_tokens", "completion_tokens")
    ),
)

st.write(report["summary"])

overview, details, run = st.tabs(
    ["Overview", "Findings", "Run details"]
)

# Overview
with overview:

    if findings:

        left, right = st.columns(2)

        with left:
            st.subheader("Findings by severity")
            st.bar_chart(pd.Series(counts))

        with right:
            st.subheader("Findings by source")
            st.bar_chart(
                pd.Series(
                    [item["source"] for item in findings]
                ).value_counts()
            )

    else:

        if report["status"] == "partial":
            st.warning("No findings reported. The review was partial.")
        else:
            st.success(
                "No findings detected. This does not prove the code is secure."
            )

    st.download_button(
        "Download report (JSON)",
        json.dumps(report, indent=2),
        "codesentinel-report.json",
        "application/json",
    )

# Findings
with details:

    levels = st.multiselect(
        "Filter by severity",
        list(ICONS),
        default=list(ICONS),
    )

    for index, item in enumerate(findings):

        if item["severity"] not in levels:
            continue

        where = (
            f"{item.get('file_path') or 'project'}:"
            f"{item.get('line') or '-'}"
        )

        with st.expander(
            f"{ICONS[item['severity']]} "
            f"{item['title']} ({where})"
        ):

            st.write(item["description"])

            if item.get("evidence"):
                st.code(item["evidence"])

            if item.get("recommendation"):
                st.info(item["recommendation"])

            st.caption(
                f"Source: {item['source']} · "
                f"Confidence: {item['confidence']:.0%}"
            )

            accept, dismiss = st.columns(2)

            if accept.button("Accept", key=f"accept_{index}"):

                try:
                    post(
                        f"/reviews/{report['review_id']}/feedback",
                        {
                            "finding_index": index,
                            "decision": "accepted",
                        },
                    )
                    st.toast("Feedback saved")

                except requests.RequestException:
                    st.error("Could not save feedback.")

            if dismiss.button("Dismiss", key=f"dismiss_{index}"):

                try:
                    post(
                        f"/reviews/{report['review_id']}/feedback",
                        {
                            "finding_index": index,
                            "decision": "dismissed",
                        },
                    )
                    st.toast("Feedback saved")

                except requests.RequestException:
                    st.error("Could not save feedback.")

            if st.button("Needs review", key=f"review_{index}"):

                try:
                    post(
                        f"/reviews/{report['review_id']}/feedback",
                        {
                            "finding_index": index,
                            "decision": "needs_review",
                        },
                    )
                    st.toast("Marked for another look")

                except requests.RequestException:
                    st.error("Could not save feedback.")

# Run details
with run:

    st.write(
        "**Tools used:**",
        ", ".join(report["tools_run"]) or "None",
    )

    st.json(report.get("gateway", {}))

    if report.get("pull_request"):

        agreed = st.checkbox(
            "I understand this will post comments "
            "on the real GitHub pull request."
        )

        if st.button(
            "Publish inline comments",
            disabled=not agreed,
        ):

            try:
                result = post(
                    f"/reviews/{report['review_id']}/publish-comments",
                    {"confirm": True},
                )
                st.success(result)

            except requests.RequestException:
                st.error("Could not publish GitHub comments.")
