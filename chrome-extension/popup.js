/**
 * Popup controller for Unmasking Fake Careers AI extension.
 */

const els = {
  apiStatus: document.getElementById("api-status"),
  apiStatusText: document.getElementById("api-status-text"),
  siteTag: document.getElementById("site-tag"),
  cacheTag: document.getElementById("cache-tag"),
  jobTitle: document.getElementById("job-title"),
  jobCompany: document.getElementById("job-company"),
  scoreSection: document.getElementById("score-section"),
  scoreRing: document.getElementById("score-ring"),
  riskScore: document.getElementById("risk-score"),
  riskBadge: document.getElementById("risk-badge"),
  scoreSummary: document.getElementById("score-summary"),
  noticeBox: document.getElementById("notice-box"),
  noticeText: document.getElementById("notice-text"),
  reasonsSection: document.getElementById("reasons-section"),
  reasonsList: document.getElementById("reasons-list"),
  reportPanel: document.getElementById("report-panel"),
  reportCategory: document.getElementById("report-category"),
  confirmReportBtn: document.getElementById("confirm-report-btn"),
  cancelReportBtn: document.getElementById("cancel-report-btn"),
  analyzeBtn: document.getElementById("analyze-btn"),
  reportBtn: document.getElementById("report-btn"),
  dashboardBtn: document.getElementById("dashboard-btn"),
};

let currentJob = null;
let currentAnalysis = null;
let currentTabId = null;

function showNotice(text, variant = "warning") {
  els.noticeBox.className = "notice";
  if (variant === "error") els.noticeBox.classList.add("error");
  if (variant === "success") els.noticeBox.classList.add("success");
  els.noticeText.textContent = text;
  els.noticeBox.classList.remove("hidden");
}

function hideNotice() {
  els.noticeBox.classList.add("hidden");
}

function getRiskClass(score) {
  if (score >= 80) return { badge: "badge-very-high", ring: "ring-very-high", label: "Very High" };
  if (score >= 60) return { badge: "badge-high", ring: "ring-high", label: "High" };
  if (score >= 30) return { badge: "badge-moderate", ring: "ring-moderate", label: "Moderate" };
  return { badge: "badge-low", ring: "ring-low", label: "Low" };
}

function renderResult(job, analysis, fromCache = false) {
  currentJob = job;
  currentAnalysis = analysis;

  els.siteTag.textContent = job?.site || "unknown";
  els.cacheTag.classList.toggle("hidden", !fromCache);
  els.jobTitle.textContent = job?.jobTitle || "Untitled job posting";
  els.jobCompany.textContent = job?.companyName || "Company not listed";

  const score = Math.max(0, Math.min(100, Math.round(Number(analysis?.risk_score || 0))));
  const riskStyle = getRiskClass(score);

  els.scoreRing.className = `score-ring ${riskStyle.ring}`;
  els.riskScore.textContent = String(score);
  els.riskBadge.className = `risk-badge ${riskStyle.badge}`;
  els.riskBadge.textContent = analysis?.risk_level || riskStyle.label;
  els.scoreSummary.textContent =
    score >= 80
      ? "Strong scam indicators detected. Avoid sharing money or personal info."
      : score >= 60
        ? "Multiple risk signals found. Verify independently before applying."
        : score >= 30
          ? "Some caution signals found. Double-check company and recruiter details."
          : "Few or no scam indicators found in visible posting content.";

  els.scoreSection.classList.remove("hidden");

  const reasons = analysis?.reasons || [];
  els.reasonsList.innerHTML = "";
  if (reasons.length) {
    for (const reason of reasons) {
      const li = document.createElement("li");
      li.textContent = reason;
      els.reasonsList.appendChild(li);
    }
    els.reasonsSection.classList.remove("hidden");
  } else {
    els.reasonsSection.classList.add("hidden");
  }

  els.reportBtn.disabled = false;
  hideNotice();
}

function renderUnsupported(job) {
  currentJob = null;
  currentAnalysis = null;
  els.siteTag.textContent = job?.site || "unsupported";
  els.cacheTag.classList.add("hidden");
  els.jobTitle.textContent = "Unsupported Page";
  els.jobCompany.textContent = "Navigate to a supported job posting to scan.";
  els.scoreSection.classList.add("hidden");
  els.reasonsSection.classList.add("hidden");
  els.reportBtn.disabled = true;
  showNotice(
    job?.reason ||
    "This page is not a supported job portal. Open LinkedIn Jobs, Indeed, Glassdoor, Naukri, Internshala, or the local demo job site.",
    "warning"
  );
}

async function sendRuntimeMessage(msg) {
  return new Promise((resolve) => {
    chrome.runtime.sendMessage(msg, (response) => {
      if (chrome.runtime.lastError) {
        resolve({ ok: false, error: chrome.runtime.lastError.message });
      } else {
        resolve(response);
      }
    });
  });
}

async function checkApiHealth() {
  const res = await sendRuntimeMessage({ type: "CHECK_API_HEALTH" });
  const online = Boolean(res?.online);
  els.apiStatus.className = `api-pill ${online ? "online" : "offline"}`;
  els.apiStatusText.textContent = online ? "API Online" : "API Offline";
}

async function getActiveTab() {
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  return tabs && tabs[0] ? tabs[0] : null;
}

async function extractFromTab(tabId) {
  return new Promise((resolve) => {
    chrome.tabs.sendMessage(tabId, { type: "EXTRACT_CURRENT_JOB" }, (response) => {
      if (chrome.runtime.lastError || !response) {
        resolve({
          ok: false,
          job: {
            supported: false,
            site: "unsupported",
            reason:
              "This page does not have an active job scanner (try reloading the page if it is a supported job site or local demo page).",
          },
        });
      } else {
        resolve(response);
      }
    });
  });
}

async function analyzeActiveTab({ forceRefresh = false } = {}) {
  els.analyzeBtn.disabled = true;
  els.analyzeBtn.textContent = "Analyzing...";
  els.reportPanel.classList.add("hidden");

  try {
    const tab = await getActiveTab();
    if (!tab) {
      showNotice("No active browser tab found.", "error");
      return;
    }
    currentTabId = tab.id;

    const extracted = await extractFromTab(tab.id);
    if (!extracted.job || !extracted.job.supported) {
      renderUnsupported(extracted.job);
      return;
    }

    const res = await sendRuntimeMessage({
      type: "ANALYZE_JOB",
      payload: extracted.job,
      cacheKey: extracted.cacheKey,
      tabId: tab.id,
      forceRefresh,
    });

    if (!res || !res.ok) {
      els.siteTag.textContent = extracted.job.site || "job";
      els.jobTitle.textContent = extracted.job.jobTitle || "Job posting";
      els.jobCompany.textContent = extracted.job.companyName || "Company not listed";
      els.reportBtn.disabled = false;
      currentJob = extracted.job;
      showNotice(res?.error || "Analysis failed.", "error");
      return;
    }

    renderResult(res.job, res.analysis, Boolean(res.fromCache));

    // Sync banner inside the active tab
    chrome.tabs.sendMessage(
      tab.id,
      {
        type: "RENDER_RESULT",
        job: res.job,
        analysis: res.analysis,
        cacheKey: extracted.cacheKey,
      },
      () => {
        // Ignore if content script unavailable
        void chrome.runtime.lastError;
      }
    );
  } finally {
    els.analyzeBtn.disabled = false;
    els.analyzeBtn.textContent = "Analyze Current Job";
  }
}

async function initPopup() {
  checkApiHealth();

  const tab = await getActiveTab();
  if (!tab) return;
  currentTabId = tab.id;

  // Try loading cached tab result first for instant rendering
  const cachedRes = await sendRuntimeMessage({ type: "GET_TAB_RESULT", tabId: tab.id });
  if (cachedRes?.result?.ok && cachedRes.result.analysis) {
    renderResult(cachedRes.result.job, cachedRes.result.analysis, true);
    return;
  }

  // Otherwise inspect page support status without forcing an unnecessary API call yet
  const extracted = await extractFromTab(tab.id);
  if (!extracted.job || !extracted.job.supported) {
    renderUnsupported(extracted.job);
  } else {
    currentJob = extracted.job;
    els.siteTag.textContent = extracted.job.site || "supported";
    els.jobTitle.textContent = extracted.job.jobTitle || "Ready to analyze";
    els.jobCompany.textContent = extracted.job.companyName || "Click 'Analyze Current Job' below.";
    els.reportBtn.disabled = false;
  }
}

els.analyzeBtn.addEventListener("click", () => analyzeActiveTab({ forceRefresh: true }));

els.reportBtn.addEventListener("click", () => {
  if (!currentJob) return;
  els.reportPanel.classList.toggle("hidden");
});

els.cancelReportBtn.addEventListener("click", () => {
  els.reportPanel.classList.add("hidden");
});

els.confirmReportBtn.addEventListener("click", async () => {
  if (!currentJob) return;
  els.confirmReportBtn.disabled = true;
  els.confirmReportBtn.textContent = "Submitting...";

  const res = await sendRuntimeMessage({
    type: "REPORT_JOB",
    job: currentJob,
    analysis: currentAnalysis,
    scamCategory: els.reportCategory.value,
  });

  els.confirmReportBtn.disabled = false;
  els.confirmReportBtn.textContent = "Submit Report";
  els.reportPanel.classList.add("hidden");

  if (res?.ok) {
    const countText = res.report?.report_count > 1 ? ` (Total confirmations: ${res.report.report_count})` : "";
    showNotice(
      `Report submitted for review. Contacts were HMAC-hashed for privacy.${countText}`,
      "success"
    );
  } else {
    showNotice(res?.error || "Could not submit scam report.", "error");
  }
});

els.dashboardBtn.addEventListener("click", async () => {
  await sendRuntimeMessage({
    type: "OPEN_DASHBOARD",
    job: currentJob,
    analysis: currentAnalysis,
  });
});

initPopup();
