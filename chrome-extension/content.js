function getCode() {
  for (const editor of document.querySelectorAll(".monaco-editor")) {
    const lines = [...editor.querySelectorAll(".view-lines .view-line")];
    const code = lines.map(line => line.textContent || "").join("\n");
    if (code.trim()) return code;
  }
  const cm = document.querySelector(".CodeMirror-code");
  if (cm) {
    const code = [...cm.querySelectorAll("pre")].map(x => x.textContent || "").join("\n");
    if (code.trim()) return code;
  }
  return "";
}

function getLanguage() {
  const text = [...document.querySelectorAll("button,[role=combobox],.ant-select-selection-item")]
    .map(x => x.innerText || x.textContent || "").join(" ");
  for (const [name, re] of [
    ["python", /\bPython\b/i], ["javascript", /\bJavaScript\b/i],
    ["typescript", /\bTypeScript\b/i], ["java", /\bJava\b/i],
    ["cpp", /C\+\+/], ["go", /\bGo\b/i], ["rust", /\bRust\b/i]
  ]) if (re.test(text)) return name;
  return "python";
}

function getContext() {
  for (const selector of ['[data-track-load="description_content"]', '[data-cy="question-content"]', '.elfjS']) {
    const element = document.querySelector(selector);
    if (element?.innerText?.trim()) return element.innerText.trim().slice(0, 2000);
  }
  return document.title || "";
}

function revealEditorLine(lineNumber) {
  const line = Number(lineNumber);
  if (!Number.isInteger(line) || line < 1) return false;
  const editors = [...document.querySelectorAll(".monaco-editor")];
  for (const editor of editors) {
    const target = editor.querySelector(`.view-line:nth-child(${line})`);
    if (target) {
      target.scrollIntoView({ behavior: "smooth", block: "center" });
      target.classList.add("codesentinel-line-highlight");
      setTimeout(() => target.classList.remove("codesentinel-line-highlight"), 2500);
      return true;
    }
  }
  return false;
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message?.type === "CODESENTINEL_GET_CODE") {
    sendResponse({ code: getCode(), language: getLanguage(), problem_context: getContext() });
  }
  if (message?.type === "CODESENTINEL_REVEAL_LINE") {
    sendResponse({ found: revealEditorLine(message.line) });
  }
});