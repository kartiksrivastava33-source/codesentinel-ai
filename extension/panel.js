const $ = (id) => document.getElementById(id);
const DEFAULT_API = "http://127.0.0.1:8000";
const ORDER = ["critical", "high", "medium", "low", "info"];
let target = null;
let busy = false;

// Turn any GitHub page URL into the request body the API expects.
function parseTarget(url) {
  const match = /^https:\/\/github\.com\/([\w.-]+)\/([\w.-]+)(?:\/pull\/(\d+))?(?:[/?#]|$)/.exec(url || "");
  const reserved = ["settings", "orgs", "marketplace", "topics", "users", "sponsors", "apps"];
  if (!match || reserved.includes(match[1])) return null;
  const [, owner, repo, pull] = match;
  const base = `https://github.com/${owner}/${repo}`;
  return pull ? { pull_request_url: `${base}/pull/${pull}` } : { repository_url: base };
}

async function refreshTarget() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  target = parseTarget(tab?.url);
  $("target").textContent = target ? Object.values(target)[0] : "Open a GitHub repository or pull request.";
  $("review").disabled = busy || !target;
}

// textContent only: findings contain untrusted repository text.
function add(parent, tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text ?? "";
  if (className) node.className = className;
  parent.append(node);
  return node;
}

function render(report) {
  $("results").replaceChildren();
  add($("results"), "p", report.summary);
  add($("results"), "p", report.pull_request_url || report.repository_url, "muted");
  const sorted = [...report.findings].sort((a, b) => ORDER.indexOf(a.severity) - ORDER.indexOf(b.severity));
  for (const f of sorted) {
    const card = add($("results"), "details", "", `finding ${f.severity}`);
    add(card, "summary", `${f.severity.toUpperCase()}: ${f.title}`);
    add(card, "p", `${f.file_path || "project"}:${f.line || "-"} · ${f.source}`, "muted");
    add(card, "p", f.description);
    if (f.evidence) add(card, "pre", f.evidence);
    if (f.recommendation) add(card, "p", f.recommendation);
  }
}

$("review").addEventListener("click", async () => {
  busy = true;
  $("review").disabled = true;
  $("results").replaceChildren();
  $("status").textContent = "Reviewing... this can take a few minutes.";
  try {
    const { api = DEFAULT_API, key = "" } = await chrome.storage.local.get(["api", "key"]);
    const response = await fetch(`${api}/reviews`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...(key && { "X-API-Key": key }) },
      body: JSON.stringify(target),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : `HTTP ${response.status}`);
    render(data);
    $("status").textContent = "";
  } catch (error) {
    $("status").textContent = `Review failed: ${error.message}. Is the API running?`;
  } finally {
    busy = false;
    refreshTarget();
  }
});

$("save").addEventListener("click", async () => {
  const api = ($("api").value.trim() || DEFAULT_API).replace(/\/+$/, "");
  // A deployed API needs the user's permission for its address.
  if (api.startsWith("https://")) {
    const granted = await chrome.permissions.request({ origins: [`${new URL(api).origin}/*`] });
    if (!granted) return void ($("status").textContent = "Permission for that address was denied.");
  }
  await chrome.storage.local.set({ api, key: $("key").value });
  $("status").textContent = "Saved.";
});

chrome.storage.local.get(["api", "key"]).then(({ api = DEFAULT_API, key = "" }) => {
  $("api").value = api;
  $("key").value = key;
});
chrome.tabs.onActivated.addListener(refreshTarget);
chrome.tabs.onUpdated.addListener((_, change) => change.url && refreshTarget());
refreshTarget();
