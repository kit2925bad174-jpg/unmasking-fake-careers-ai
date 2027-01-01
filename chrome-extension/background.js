/**
 * Manifest V3 Service Worker for Unmasking Fake Careers AI.
 * Handles API communication with FastAPI backend, caching, scan history,
 * icon badges, Chrome notifications (Low + High risk), and passing job data
 * to the Student Dashboard URL.
 */

const API_BASE = "https://unmasking-fake-careers-ai.onrender.com";
const DEFAULT_DASHBOARD_URL = "https://unmasking-fake-careers-ai.vercel.app"; // <-- Verify your exact Vercel URL
const CACHE_TTL_MS = 15 * 60 * 1000; // 15 minutes
const MAX_CACHE_ENTRIES = 50;
const MAX_HISTORY_ENTRIES = 30;

const STORAGE_KEYS = {
  cache: "ufc_analysis_cache",
  latestByTab: "ufc_latest_by_tab",
  notified: "ufc_notified_keys",
  dashboardUrl: "ufc_dashboard_url",
  history: "ufc_scan_history",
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

async function saveScanHistory(cacheKey, job, analysis) {
  const history = await getStorageValue(STORAGE_KEYS.history, []);
  const entry = {
    cacheKey,
    jobTitle: job.jobTitle || "Untitled Job",
    companyName: job.companyName || "Unknown Company",
    url: job.applicationUrl || job.pageUrl || "",
    riskScore: Number(analysis?.risk_score || 0),
    riskLevel: analysis?.risk_level || "Low",
    reasons: (analysis?.reasons || []).slice(0, 3),
    scannedAt: Date.now(),
  };

  const filtered = history.filter((item) => item.cacheKey !== cacheKey);
  filtered.unshift(entry);
  await setStorageValue(STORAGE_KEYS.history, filtered.slice(0, MAX_HISTORY_ENTRIES));
}

function updateTabBadge(tabId, analysis) {
  if (typeof tabId !== "number") return;
  const score = Number(analysis?.risk_score || 0);

  let text = "OK";
  let color = "#10b981"; // Green

  if (score >= 80) {
    text = "!!";
    color = "#ef4444"; // Red
  } else if (score >= 60) {
    text = "HIGH";
    color = "#f97316"; // Orange
  } else if (score >= 30) {
    text = "MED";
    color = "#eab308"; // Yellow
  }

  try {
    chrome.action.setBadgeText({ tabId, text });
    chrome.action.setBadgeBackgroundColor({ tabId, color });
  } catch (err) {
    console.warn("Badge update failed:", err);
  }
}

async function maybeNotifyRisk(cacheKey, job, analysis) {
  const score = Number(analysis?.risk_score || 0);

  const notified = await getStorageValue(STORAGE_KEYS.notified, {});
  if (notified[cacheKey] && Date.now() - notified[cacheKey] < CACHE_TTL_MS) {
    return;
  }

  const level =
    analysis?.risk_level ||
    (score >= 80 ? "Very High" : score >= 60 ? "High" : score >= 30 ? "Medium" : "Low");
  const titleText = job.jobTitle || "Job posting";
  const companyText = job.companyName ? ` at ${job.companyName}` : "";

  let notifTitle = `${level} Risk (${score}/100) — Looks Safe`;
  let notifMessage = `${titleText}${companyText} has no major scam indicators. Always verify via the official portal.`;
  let priority = 0;

  if (score >= 80) {
    notifTitle = `🚨 ${level} Scam Risk (${score}/100)`;
    notifMessage = `${titleText}${companyText} triggered strong fraud warnings! Click the extension for details.`;
    priority = 2;
  } else if (score >= 60) {
    notifTitle = `⚠️ ${level} Scam Risk (${score}/100)`;
    notifMessage = `${titleText}${companyText} triggered fraud warning indicators. Check before applying.`;
    priority = 1;
  } else if (score >= 30) {
    notifTitle = `🟡 ${level} Risk (${score}/100)`;
    notifMessage = `${titleText}${companyText} has a few caution signs. Review details in the extension.`;
    priority = 0;
  }

  try {
    chrome.notifications.create(`ufc-${Date.now()}`, {
      type: "basic",
      iconUrl: "icons/icon128.png",
      title: notifTitle,
      message: notifMessage,
      priority,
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
    updateTabBadge(tabId, cached.analysis);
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
    await saveScanHistory(cacheKey, payload, analysis);
    updateTabBadge(tabId, analysis);
    await maybeNotifyRisk(cacheKey, payload, analysis);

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

async function handleOpenDashboard(message) {
  const baseUrl = await getStorageValue(STORAGE_KEYS.dashboardUrl, DEFAULT_DASHBOARD_URL);
  const urlObj = new URL(baseUrl);

  // Pass current tab's job analysis to the Dashboard via query params
  if (message?.job && message?.analysis) {
    urlObj.searchParams.set("source", "extension");
    if (message.job.jobTitle) urlObj.searchParams.set("title", message.job.jobTitle);
    if (message.job.companyName) urlObj.searchParams.set("company", message.job.companyName);
    if (message.job.applicationUrl || message.job.pageUrl) {
      urlObj.searchParams.set("url", message.job.applicationUrl || message.job.pageUrl);
    }
    urlObj.searchParams.set("score", String(message.analysis.risk_score ?? 0));
    urlObj.searchParams.set("level", message.analysis.risk_level || "Low");
  }

  const finalUrl = urlObj.toString();
  await chrome.tabs.create({ url: finalUrl });
  return { ok: true, url: finalUrl };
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
  if (message.type === "GET_SCAN_HISTORY") {
    getStorageValue(STORAGE_KEYS.history, []).then((history) => {
      sendResponse({ ok: true, history });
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
    handleOpenDashboard(message).then(sendResponse);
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