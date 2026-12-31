/**
- Manifest V3 Service Worker for Unmasking Fake Careers AI.
- Handles API communication with FastAPI backend, caching in chrome.storage.local,
- and Chrome notifications for High / Very High risk job postings.
 */

const API_BASE = "https://unmasking-fake-careers-ai.onrender.com";
const DEFAULT_DASHBOARD_URL = "https://unmasking-fake-careers-ai.vercel.app"; // <-- Itha unga exact Vercel URL-ku maathikkonga
const CACHE_TTL_MS = 15 * 60 * 1000; // 15 minutes
const MAX_CACHE_ENTRIES = 50;

const STORAGE_KEYS = {
  cache: "ufc_analysis_cache",
  latestByTab: "ufc_latest_by_tab",
  notified: "ufc_notified_keys",
  dashboardUrl: "ufc_dashboard_url",
};

async function getStorageValue(key, fallback) {
  const data = await chrome.storage.local.get(key);
  return data[key] !== undefined ? data[key] : fallback;
}

async function setStorageValue(key, value) {
  await chrome.storage.local.set({ [key]: value });
}

function pruneCache(cacheObj) {
  const entries = Object.entries(cacheObj || {});
  if (entries.length <= MAX_CACHE_ENTRIES) return cacheObj || {};
  entries.sort((a, b) => (b[1].cachedAt || 0) - (a[1].cachedAt || 0));
  return Object.fromEntries(entries.slice(0, MAX_CACHE_ENTRIES));
}

async function saveTabResult(tabId, resultObj) {
  if (typeof tabId !== "number") return;
  const latestByTab = await getStorageValue(STORAGE_KEYS.latestByTab, {});
  latestByTab[String(tabId)] = resultObj;
  await setStorageValue(STORAGE_KEYS.latestByTab, latestByTab);
}

async function maybeNotifyHighRisk(cacheKey, job, analysis) {
  const score = Number(analysis?.risk_score || 0);
  if (score < 60) return;

  const notified = await getStorageValue(STORAGE_KEYS.notified, {});
  if (notified[cacheKey] && Date.now() - notified[cacheKey] < CACHE_TTL_MS) {
    return;
  }

  const level = analysis.risk_level || (score >= 80 ? "Very High" : "High");
  const titleText = job.jobTitle || "Job posting";
  const companyText = job.companyName ? ` at ${job.companyName}` : "";

  try {
    chrome.notifications.create(`ufc-${Date.now()}`, {
      type: "basic",
      iconUrl: "icons/icon128.png",
      title: `${level} Scam Risk (${score}/100)`,
      message: `${titleText}${companyText} triggered fraud warning indicators. Click the extension for details.`,
      priority: score >= 80 ? 2 : 1,
    });
    notified[cacheKey] = Date.now();
    await setStorageValue(STORAGE_KEYS.notified, pruneCache(notified));
  } catch (err) {
    console.warn("Notification failed:", err);
  }
}

async function handleAnalyzeJob(message, sender) {
  const { payload, cacheKey, forceRefresh = false } = message;
  const tabId = typeof message.tabId === "number" ? message.tabId : sender?.tab?.id;

  if (!payload || !payload.description) {
    return { ok: false, error: "Missing visible job description for analysis." };
  }

  const cache = await getStorageValue(STORAGE_KEYS.cache, {});
  const cached = cache[cacheKey];

  if (!forceRefresh && cached && Date.now() - cached.cachedAt < CACHE_TTL_MS) {
    const wrapped = {
      ok: true,
      fromCache: true,
      job: payload,
      analysis: cached.analysis,
      analyzedAt: cached.cachedAt,
    };
    await saveTabResult(tabId, wrapped);
    return wrapped;
  }

  const requestBody = {
    job_title: payload.jobTitle || null,
    company_name: payload.companyName || null,
    job_description: payload.description,
    job_url: payload.applicationUrl || payload.pageUrl || null,
    recruiter_email: payload.recruiterEmail || null,
  };

  try {
    const response = await fetch(`${API_BASE}/api/analyze-job`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(requestBody),
    });

    if (!response.ok) {
      let detail = `Backend returned HTTP ${response.status}.`;
      try {
        const errJson = await response.json();
        if (errJson?.detail) detail = String(errJson.detail);
      } catch {
        // Ignore JSON parse errors on non-JSON error responses
      }
      return { ok: false, error: detail, job: payload };
    }

    const analysis = await response.json();
    const now = Date.now();

    cache[cacheKey] = { analysis, cachedAt: now };
    await setStorageValue(STORAGE_KEYS.cache, pruneCache(cache));

    const wrapped = {
      ok: true,
      fromCache: false,
      job: payload,
      analysis,
      analyzedAt: now,
    };
    await saveTabResult(tabId, wrapped);
    await maybeNotifyHighRisk(cacheKey, payload, analysis);

    return wrapped;
  } catch {
    return {
      ok: false,
      offline: true,
      job: payload,
      error:
        "Could not reach Unmasking Fake Careers AI API at https://unmasking-fake-careers-ai.onrender.com. " +
        "The server might be waking up—please wait 30–50 seconds and try again.",
    };
  }
}

async function handleReportJob(message) {
  const { job, analysis, scamCategory = "advance_fee", notes = "" } = message;
  if (!job) {
    return { ok: false, error: "No job details available to report." };
  }

  const descParts = [];
  if (notes && notes.trim()) descParts.push(notes.trim());
  if (analysis?.reasons?.length) {
    descParts.push("Flagged indicators: " + analysis.reasons.slice(0, 4).join(" | "));
  }
  if (descParts.length === 0) {
    descParts.push("User reported suspicious job posting via browser extension.");
  }

  const reportBody = {
    company_name: job.companyName || null,
    job_title: job.jobTitle || null,
    job_url: job.applicationUrl || job.pageUrl || null,
    contact_value: job.recruiterEmail || null,
    contact_type: job.recruiterEmail ? "email" : null,
    scam_category: scamCategory,
    description: descParts.join(" ").slice(0, 4500),
  };

  try {
    const response = await fetch(`${API_BASE}/api/scam-reports`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(reportBody),
    });

    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      return { ok: false, error: data?.detail || `Failed to submit report (HTTP ${response.status}).` };
    }
    return { ok: true, report: data };
  } catch {
    return {
      ok: false,
      offline: true,
      error: "Could not reach backend API at https://unmasking-fake-careers-ai.onrender.com to submit the report.",
    };
  }
}

async function handleCheckHealth() {
  try {
    const res = await fetch(`${API_BASE}/health`, { method: "GET" });
    return { online: res.ok };
  } catch {
    return { online: false };
  }
}

async function handleOpenDashboard() {
  const dashboardUrl = await getStorageValue(STORAGE_KEYS.dashboardUrl, DEFAULT_DASHBOARD_URL);
  await chrome.tabs.create({ url: dashboardUrl });
  return { ok: true, url: dashboardUrl };
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (!message || !message.type) return false;

  if (message.type === "ANALYZE_JOB") {
    handleAnalyzeJob(message, sender).then(sendResponse);
    return true;
  }
  if (message.type === "GET_TAB_RESULT") {
    getStorageValue(STORAGE_KEYS.latestByTab, {}).then((latestByTab) => {
      sendResponse({ ok: true, result: latestByTab[String(message.tabId)] || null });
    });
    return true;
  }
  if (message.type === "SAVE_TAB_STATE") {
    saveTabResult(message.tabId ?? sender?.tab?.id, message.state).then(() => {
      sendResponse({ ok: true });
    });
    return true;
  }
  if (message.type === "REPORT_JOB") {
    handleReportJob(message).then(sendResponse);
    return true;
  }
  if (message.type === "CHECK_API_HEALTH") {
    handleCheckHealth().then(sendResponse);
    return true;
  }
  if (message.type === "OPEN_DASHBOARD") {
    handleOpenDashboard().then(sendResponse);
    return true;
  }
  return false;
});

chrome.tabs.onRemoved.addListener(async (tabId) => {
  const latestByTab = await getStorageValue(STORAGE_KEYS.latestByTab, {});
  if (latestByTab[String(tabId)]) {
    delete latestByTab[String(tabId)];
    await setStorageValue(STORAGE_KEYS.latestByTab, latestByTab);
  }
});