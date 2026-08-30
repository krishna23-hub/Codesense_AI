const MAX_CODE_LENGTH = 15000;

const examples = {
  Python: `def divide(a, b):
    return a / b

print(divide(10, 0))
`,
  C: `#include <stdio.h>

int main() {
    int nums[3] = {1, 2, 3};
    printf("%d\\n", nums[5]);
    return 0;
}
`,
  "C++": `#include <iostream>
using namespace std;

int main() {
    int *p;
    cout << *p << endl;
    return 0;
}
`,
  Java: `public class Demo {
    public static void main(String[] args) {
        String text = null;
        System.out.println(text.length());
    }
}
`,
  JavaScript: `function total(items) {
  let sum = 0;
  for (let i = 0; i <= items.length; i++) {
    sum += items[i].price;
  }
  return sum;
}

console.log(total([{ price: 10 }]));
`,
};

const els = {
  language: document.getElementById("language"),
  codeInput: document.getElementById("codeInput"),
  beginnerMode: document.getElementById("beginnerMode"),
  analyzeBtn: document.getElementById("analyzeBtn"),
  exampleBtn: document.getElementById("exampleBtn"),
  clearBtn: document.getElementById("clearBtn"),
  charCounter: document.getElementById("charCounter"),
  apiStatus: document.getElementById("apiStatus"),
  emptyState: document.getElementById("emptyState"),
  loadingState: document.getElementById("loadingState"),
  errorBanner: document.getElementById("errorBanner"),
  results: document.getElementById("results"),
  resultToolbar: document.getElementById("resultToolbar"),
  overviewSummary: document.getElementById("overviewSummary"),
  conceptList: document.getElementById("conceptList"),
  scoreValue: document.getElementById("scoreValue"),
  scoreRing: document.getElementById("scoreRing"),
  scoreBar: document.getElementById("scoreBar"),
  simpleExplanation: document.getElementById("simpleExplanation"),
  lineByLine: document.getElementById("lineByLine"),
  bugsContainer: document.getElementById("bugsContainer"),
  fixedCode: document.getElementById("fixedCode"),
  changesText: document.getElementById("changesText"),
  timeComplexity: document.getElementById("timeComplexity"),
  spaceComplexity: document.getElementById("spaceComplexity"),
  complexityNote: document.getElementById("complexityNote"),
  improvementsContainer: document.getElementById("improvementsContainer"),
  copyCodeBtn: document.getElementById("copyCodeBtn"),
  copyExplanationBtn: document.getElementById("copyExplanationBtn"),
  downloadBtn: document.getElementById("downloadBtn"),
  clearAnalysisBtn: document.getElementById("clearAnalysisBtn"),
};

let lastAnalysis = null;

function apiBase() {
  return window.location.protocol === "file:" ? "http://127.0.0.1:8000" : "";
}

function updateCounter() {
  const length = els.codeInput.value.length;
  els.charCounter.textContent = `${length} / ${MAX_CODE_LENGTH}`;
  els.charCounter.classList.toggle("warn", length >= MAX_CODE_LENGTH * 0.9 && length < MAX_CODE_LENGTH);
  els.charCounter.classList.toggle("danger", length >= MAX_CODE_LENGTH);
}

function setStatus(text) {
  els.apiStatus.textContent = text;
}

function showError(message) {
  els.errorBanner.hidden = false;
  els.errorBanner.textContent = message;
}

function hideError() {
  els.errorBanner.hidden = true;
  els.errorBanner.textContent = "";
}

function friendlyError(error, fallback) {
  if (!error) return fallback;
  if (typeof error === "string") return error;
  if (Array.isArray(error)) {
    const first = error[0];
    return first?.msg || fallback;
  }
  return error.detail || error.message || fallback;
}

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.classList.toggle("active", tab.dataset.tab === name);
  });
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.hidden = panel.id !== `panel-${name}`;
  });
}

function renderOverview(data) {
  const score = Number(data.quality_score ?? data.overview?.quality_score ?? 0);
  els.overviewSummary.textContent = data.overview?.what_it_does || "No overview available.";
  els.conceptList.innerHTML = "";
  (data.overview?.main_concepts || []).forEach((concept) => {
    const li = document.createElement("li");
    li.textContent = concept;
    els.conceptList.appendChild(li);
  });
  els.scoreValue.textContent = String(score);
  els.scoreBar.style.width = `${score}%`;
  els.scoreRing.style.background = `conic-gradient(#4dd0c2 ${score}%, #243056 ${score}% 100%)`;
  const scoreLabel = document.getElementById("scoreLabel");
  if (scoreLabel) {
    if (score >= 85) scoreLabel.textContent = "Strong quality";
    else if (score >= 70) scoreLabel.textContent = "Good quality";
    else if (score >= 50) scoreLabel.textContent = "Needs improvement";
    else scoreLabel.textContent = "Weak quality";
  }
}

function renderExplanation(data) {
  els.simpleExplanation.textContent = data.explanation || "No explanation returned.";
  els.lineByLine.innerHTML = "";
  const lines = data.line_by_line || [];
  if (!lines.length) {
    els.lineByLine.innerHTML = "<p class=\"muted\">No line-by-line notes were returned.</p>";
    return;
  }
  lines.forEach((item) => {
    const div = document.createElement("div");
    div.className = "line-item";
    const code = document.createElement("code");
    code.textContent = `L${item.line}: ${item.code || ""}`;
    const p = document.createElement("p");
    p.textContent = item.explanation || "";
    div.append(code, p);
    els.lineByLine.appendChild(div);
  });
}

function renderBugs(data) {
  const errors = data.errors || [];
  if (!errors.length) {
    els.bugsContainer.innerHTML = '<p class="ok-message">✓ No major issues detected.</p>';
    return;
  }

  els.bugsContainer.innerHTML = "";
  errors.forEach((issue) => {
    const card = document.createElement("div");
    card.className = "issue";
    const severity = (issue.severity || "Medium").toLowerCase();

    const badge = document.createElement("span");
    badge.className = `badge ${severity}`;
    badge.textContent = issue.severity || "Medium";

    const heading = document.createElement("h3");
    heading.textContent = issue.type || "Issue";

    const problem = document.createElement("p");
    const problemLabel = document.createElement("strong");
    problemLabel.textContent = "Problem: ";
    problem.append(problemLabel, document.createTextNode(issue.problem || ""));

    const why = document.createElement("p");
    const whyLabel = document.createElement("strong");
    whyLabel.textContent = "Why it happens: ";
    why.append(whyLabel, document.createTextNode(issue.why || ""));

    card.append(badge, heading, problem, why);
    els.bugsContainer.appendChild(card);
  });
}

function renderImprovements(data) {
  const groups = data.improvements || {};
  const labels = {
    readability: "Readability",
    performance: "Performance",
    error_handling: "Error handling",
    structure: "Code structure",
    general: "General improvements",
  };
  els.improvementsContainer.innerHTML = "";
  Object.entries(labels).forEach(([key, title]) => {
    const items = Array.isArray(groups) ? (key === "general" ? groups : []) : groups[key] || [];
    const block = document.createElement("div");
    const heading = document.createElement("h3");
    heading.textContent = title;
    const list = document.createElement("ul");
    if (!items.length) {
      const li = document.createElement("li");
      li.className = "muted";
      li.textContent = "No specific suggestions.";
      list.appendChild(li);
    } else {
      items.forEach((tip) => {
        const li = document.createElement("li");
        li.textContent = tip;
        list.appendChild(li);
      });
    }
    block.append(heading, list);
    els.improvementsContainer.appendChild(block);
  });
}

function renderAnalysis(data) {
  lastAnalysis = data;
  els.emptyState.hidden = true;
  els.results.hidden = false;
  els.resultToolbar.hidden = false;
  renderOverview(data);
  renderExplanation(data);
  renderBugs(data);
  els.fixedCode.textContent = data.fixed_code || "";
  els.changesText.textContent = data.changes || "";
  els.timeComplexity.textContent = data.complexity?.time || "N/A";
  els.spaceComplexity.textContent = data.complexity?.space || "N/A";
  els.complexityNote.textContent = data.complexity?.explanation || "";
  renderImprovements(data);
  switchTab("overview");
}

function analysisToText(data) {
  const concepts = (data.overview?.main_concepts || []).join(", ");
  const errors = (data.errors || [])
    .map(
      (issue) =>
        `- [${issue.severity}] ${issue.type}: ${issue.problem} (${issue.why})`
    )
    .join("\n");
  return [
    "Krishn BETA Analysis",
    "=====================",
    "",
    `Quality score: ${data.quality_score}`,
    `Overview: ${data.overview?.what_it_does || ""}`,
    `Concepts: ${concepts}`,
    "",
    "Explanation",
    data.explanation || "",
    "",
    "Errors",
    errors || "No major issues detected.",
    "",
    "Fixed code",
    data.fixed_code || "",
    "",
    "Changes",
    data.changes || "",
    "",
    `Time: ${data.complexity?.time}`,
    `Space: ${data.complexity?.space}`,
    data.complexity?.explanation || "",
  ].join("\n");
}

async function copyText(value, successLabel, button) {
  if (!value) {
    showError("Nothing to copy yet.");
    return;
  }
  try {
    await navigator.clipboard.writeText(value);
    setStatus(successLabel);
    if (button) {
      const original = button.textContent;
      button.textContent = "Copied";
      setTimeout(() => {
        button.textContent = original;
      }, 1600);
    }
  } catch {
    showError("Copy failed. Select the text and copy it manually.");
  }
}

function setBusy(isBusy) {
  els.analyzeBtn.disabled = isBusy;
  els.exampleBtn.disabled = isBusy;
  els.clearBtn.disabled = isBusy;
}

async function analyzeCode() {
  hideError();
  const code = els.codeInput.value;
  const language = els.language.value;

  if (!code.trim()) {
    showError("Please paste some code before analyzing.");
    return;
  }
  if (!language) {
    showError("Please select a programming language.");
    return;
  }
  if (code.length > MAX_CODE_LENGTH) {
    showError(`Code is too long. Keep it under ${MAX_CODE_LENGTH} characters.`);
    return;
  }

  setBusy(true);
  els.loadingState.hidden = false;
  els.emptyState.hidden = true;
  els.results.hidden = true;
  setStatus("Analyzing...");

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 90000);
    const response = await fetch(`${apiBase()}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        code,
        language,
        beginner_mode: els.beginnerMode.checked,
      }),
      signal: controller.signal,
    });
    clearTimeout(timeoutId);

    let payload = {};
    try {
      payload = await response.json();
    } catch {
      throw new Error("The server returned an unexpected response.");
    }

    if (!response.ok) {
      throw new Error(
        friendlyError(payload.detail, "Analysis failed. Please try again.")
      );
    }

    renderAnalysis(payload);
    setStatus("Analysis complete");
  } catch (error) {
    if (lastAnalysis) {
      els.results.hidden = false;
      els.resultToolbar.hidden = false;
      els.emptyState.hidden = true;
    } else {
      els.emptyState.hidden = false;
    }
    if (error?.name === "AbortError") {
      showError("Analysis timed out. Please try a smaller snippet.");
    } else if (error instanceof TypeError) {
      showError(
        window.location.protocol === "file:"
          ? "Network error. Start the backend locally, then try again."
          : "Network error. Could not reach the analysis server. Please try again."
      );
    } else {
      showError(error.message || "Something went wrong while analyzing your code.");
    }
    setStatus("Error");
  } finally {
    setBusy(false);
    els.loadingState.hidden = true;
  }
}

function clearEditor() {
  els.codeInput.value = "";
  updateCounter();
}

function clearAnalysis() {
  lastAnalysis = null;
  els.results.hidden = true;
  els.resultToolbar.hidden = true;
  els.emptyState.hidden = false;
  hideError();
  setStatus("Ready");
}

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => switchTab(tab.dataset.tab));
});

els.codeInput.addEventListener("input", updateCounter);
els.analyzeBtn.addEventListener("click", analyzeCode);
els.exampleBtn.addEventListener("click", () => {
  els.codeInput.value = examples[els.language.value] || examples.Python;
  updateCounter();
});
els.clearBtn.addEventListener("click", clearEditor);
els.clearAnalysisBtn.addEventListener("click", clearAnalysis);
els.copyCodeBtn.addEventListener("click", () => {
  copyText(els.fixedCode.textContent, "Fixed code copied", els.copyCodeBtn);
});
els.copyExplanationBtn.addEventListener("click", () => {
  const text = [els.simpleExplanation.textContent, "", els.changesText.textContent]
    .filter(Boolean)
    .join("\n\n");
  copyText(text, "Explanation copied", els.copyExplanationBtn);
});
els.downloadBtn.addEventListener("click", () => {
  if (!lastAnalysis) return;
  const blob = new Blob([analysisToText(lastAnalysis)], { type: "text/plain" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "krishn-beta-analysis.txt";
  link.click();
  URL.revokeObjectURL(url);
});

async function checkHealth() {
  try {
    const response = await fetch(`${apiBase()}/health`);
    if (response.ok) setStatus("Ready");
    else setStatus("Backend issue");
  } catch {
    setStatus("Backend offline");
  }
}

updateCounter();
checkHealth();
