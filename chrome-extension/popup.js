
const API = "http://127.0.0.1:8000";

const $ = id => document.getElementById(id);

let tab;

async function init() {
  [tab] = await chrome.tabs.query({
    active: true,
    currentWindow: true
  });

  const onLeetCode = !!tab?.url &&
    /^https:\/\/([a-z0-9-]+\.)?leetcode\.com\//i.test(tab.url);

  $("pageStatus").textContent = onLeetCode
    ? "LeetCode detected. You can extract your solution."
    : "Select a review mode below.";

  $("extractBtn").disabled = !onLeetCode;

  updateMode();
}

function updateMode() {
  const mode = $("mode").value;

  const isSnippet = mode === "leetcode";
  const isRepository = mode === "repository";

  $("snippetSection").classList.toggle("hidden", !isSnippet);
  $("githubSection").classList.toggle("hidden", isSnippet);

  $("branchSection").classList.toggle("hidden", !isRepository);

  $("reviewBtn").textContent = isSnippet
    ? "Review my code"
    : isRepository
      ? "Review repository"
      : "Review pull request";

  $("extractBtn").disabled =
    !isSnippet ||
    !tab?.url ||
    !/^https:\/\/([a-z0-9-]+\.)?leetcode\.com\//i.test(tab.url);
}

$("mode").addEventListener("change", updateMode);

$("extractBtn").addEventListener("click", async () => {
  $("status").textContent = "Reading LeetCode editor…";

  try {
    const data = await chrome.tabs.sendMessage(tab.id, {
      type: "CODESENTINEL_GET_CODE"
    });

    if (!data?.code?.trim()) {
      throw new Error("Editor code not detected. Paste it manually.");
    }

    $("code").value = data.code;
    $("language").value = data.language || "python";
    $("context").value = data.problem_context || "";

    $("status").textContent =
      `Extracted ${data.code.length} characters.`;

  } catch (error) {
    $("status").textContent =
      error.message || "Could not read editor.";
  }
});

function addText(parent, tag, className, value) {
  if (value === null || value === undefined || value === "") return;

  const element = document.createElement(tag);

  if (className) element.className = className;

  element.textContent = value;
  parent.appendChild(element);
}

async function revealLine(line) {
  if (!tab?.id || !line) return;

  try {
    const result = await chrome.tabs.sendMessage(tab.id, {
      type: "CODESENTINEL_REVEAL_LINE",
      line
    });

    $("status").textContent = result?.found
      ? `Navigated to line ${line}.`
      : `Line ${line} could not be located.`;

  } catch {
    $("status").textContent =
      "Reload the LeetCode tab to enable line navigation.";
  }
}

function showComplexity(report) {
  const box = $("complexity");
  box.replaceChildren();

  const value = report.complexity || report.complexity_analysis;

  if (!value) {
    box.classList.add("hidden");
    return;
  }

  box.classList.remove("hidden");

  addText(box, "h3", "", "Algorithm Complexity");

  if (typeof value === "string") {
    addText(box, "p", "", value);
    return;
  }

  const grid = document.createElement("div");
  grid.className = "complexity-grid";

  const time = document.createElement("div");
  time.className = "complexity-item";

  addText(time, "span", "complexity-label", "TIME COMPLEXITY");
  addText(
    time,
    "strong",
    "complexity-value",
    value.time_complexity || value.time || "Unknown"
  );

  const space = document.createElement("div");
  space.className = "complexity-item";

  addText(space, "span", "complexity-label", "SPACE COMPLEXITY");
  addText(
    space,
    "strong",
    "complexity-value",
    value.space_complexity || value.space || "Unknown"
  );

  grid.appendChild(time);
  grid.appendChild(space);
  box.appendChild(grid);

  addText(
    box,
    "p",
    "complexity-explanation",
    value.explanation || value.reasoning || ""
  );

  if (typeof value.confidence === "number") {
    const confidence = Math.round(
      Math.max(0, Math.min(1, value.confidence)) * 100
    );

    addText(
      box,
      "p",
      "complexity-confidence",
      `AI confidence: ${confidence}%`
    );
  }

  addText(
    box,
    "p",
    "complexity-disclaimer",
    "AI-generated estimate, not a verified measurement."
  );
}

function showReport(report) {
  $("results").classList.remove("hidden");

  const findings = Array.isArray(report.findings)
    ? report.findings
    : [];

  $("count").textContent = `${findings.length} finding(s)`;

  $("summary").textContent =
    report.summary || `Review status: ${report.status}`;

  $("guidance").textContent =
    report.test_guidance || report.fix_policy || "";

  showComplexity(report);

  const root = $("findings");
  root.replaceChildren();

  if (!findings.length) {
    addText(
      root,
      "p",
      "summary",
      report.status === "partial"
        ? "Review was partial. No findings were returned."
        : "No findings returned. This does not guarantee correctness."
    );
    return;
  }

  const groups = new Map();

  for (const finding of findings) {
    const category = String(
      finding.category || "other"
    ).replaceAll("_", " ");

    if (!groups.has(category)) groups.set(category, []);

    groups.get(category).push(finding);
  }

  for (const [category, items] of groups) {
    addText(
      root,
      "h3",
      "category-heading",
      `${category} · ${items.length}`
    );

    for (const finding of items) {
      const card = document.createElement("article");
      card.className = "finding";

      const top = document.createElement("div");
      top.className = "top";

      addText(top, "h3", "", finding.title || "Finding");

      const severity = document.createElement("span");
      const level = String(
        finding.severity || "medium"
      ).toLowerCase();

      severity.className =
        "severity " +
        (["critical", "high", "medium", "low", "info"].includes(level)
          ? level
          : "medium");

      severity.textContent = level;
      top.appendChild(severity);
      card.appendChild(top);

      addText(card, "p", "", finding.description || "");

      if (finding.file_path || finding.line) {
        addText(
          card,
          "p",
          "meta",
          `${finding.file_path || "Snippet"}${
            finding.line ? `:${finding.line}` : ""
          }`
        );
      }

      if (finding.recommendation) {
        addText(
          card,
          "p",
          "",
          `Recommendation: ${finding.recommendation}`
        );
      }

      if (finding.evidence) {
        addText(
          card,
          "p",
          "meta",
          `Evidence: ${finding.evidence}`
        );
      }

      if (
        $("mode").value === "leetcode" &&
        Number.isInteger(finding.line) &&
        finding.line > 0
      ) {
        const button = document.createElement("button");

        button.type = "button";
        button.className = "line-button";
        button.textContent = `Show line ${finding.line} in LeetCode`;

        button.addEventListener("click", () => {
          revealLine(finding.line);
        });

        card.appendChild(button);
      }

      root.appendChild(card);
    }
  }
}

async function reviewSnippet() {
  const code = $("code").value;

  if (!code.trim()) {
    throw new Error("Add code or extract it from LeetCode.");
  }

  if (new TextEncoder().encode(code).length > 50000) {
    throw new Error("Code exceeds the 50 KB limit.");
  }

  return fetch(`${API}/reviews/snippet`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      code,
      language: $("language").value,
      problem_context: $("context").value.slice(0, 2000)
    })
  });
}

async function reviewGitHub() {
  const mode = $("mode").value;
  const url = $("githubUrl").value.trim();

  if (!url) {
    throw new Error("Enter a GitHub URL.");
  }

  let body;

  if (mode === "repository") {
    if (!/^https:\/\/github\.com\/[^/]+\/[^/]+\/?$/i.test(url)) {
      throw new Error(
        "Enter a repository URL like https://github.com/owner/repository"
      );
    }

    body = {
      repository_url: url,
      branch: $("branch").value.trim() || null
    };

  } else {
    if (!/^https:\/\/github\.com\/[^/]+\/[^/]+\/pull\/\d+\/?$/i.test(url)) {
      throw new Error(
        "Enter a pull request URL like https://github.com/owner/repository/pull/123"
      );
    }

    body = {
      pull_request_url: url
    };
  }

  return fetch(`${API}/reviews`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(body)
  });
}

$("reviewBtn").addEventListener("click", async () => {
  const button = $("reviewBtn");

  button.disabled = true;
  button.textContent = "Reviewing…";

  $("status").textContent =
    "Review in progress. This may take a little while.";

  $("results").classList.add("hidden");

  try {
    const mode = $("mode").value;

    const response = mode === "leetcode"
      ? await reviewSnippet()
      : await reviewGitHub();

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
      const detail = data.detail;

      throw new Error(
        typeof detail === "string"
          ? detail
          : `Backend returned ${response.status}`
      );
    }

    showReport(data);

    $("status").textContent =
      `${data.status || "Review complete"} · ${data.review_id || ""}`;

  } catch (error) {
    $("status").textContent =
      `${error.message} Check that FastAPI is running at ${API}.`;

  } finally {
    button.disabled = false;
    updateMode();
  }
});

init();
