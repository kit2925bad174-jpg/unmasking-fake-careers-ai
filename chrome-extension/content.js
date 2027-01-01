/**
 * Content script for Unmasking Fake Careers AI.
 * Extracts visible job data via site adapters with debouncing & caching,
 * requests analysis from background.js, and injects a non-intrusive Shadow DOM
 * floating status/warning banner automatically for every supported job posting.
 */
(function () {
  "use strict";

  const DEBOUNCE_MS = 650;
  const BANNER_HOST_ID = "ufc-ai-warning-banner-host";

  let debounceTimer = null;
  let lastAnalyzedKey = null;
  let dismissedKey = null;
  let lastUrl = window.location.href;

  function buildCacheKey(job) {
    const raw = [
      job.site || "",
      job.jobTitle || "",
      job.companyName || "",
      job.applicationUrl || "",
      job.recruiterEmail || "",
      (job.description || "").slice(0, 220),
    ]
      .join("|")
      .toLowerCase();

    // Fast non-cryptographic FNV-1a 32-bit hash for client cache keying
    let hash = 0x811c9dc5;
    for (let i = 0; i < raw.length; i++) {
      hash ^= raw.charCodeAt(i);
      hash = Math.imul(hash, 0x01000193);
    }
    return `job_${(hash >>> 0).toString(16)}`;
  }

  function extractJobData() {
    const adapters = window.UFCSiteAdapters || {};
    if (adapters.demoSite && adapters.demoSite.matches()) {
      return adapters.demoSite.extract();
    }
    if (adapters.generic) {
      return adapters.generic.extract();
    }
    return {
      supported: false,
      site: "unsupported",
      reason: "No site adapter available for this page.",
      url: window.location.href,
    };
  }

  function removeBanner() {
    const existing = document.getElementById(BANNER_HOST_ID);
    if (existing) existing.remove();
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function renderWarningBanner(job, analysis, cacheKey) {
    const score = Number(analysis?.risk_score || 0);
    if (dismissedKey === cacheKey) {
      return;
    }

    removeBanner();

    let accent = "#10b981"; // Green (Low Risk)
    let badgeBg = "rgba(16, 185, 129, 0.18)";
    let levelLabel = analysis?.risk_level || "Low";

    if (score >= 80) {
      accent = "#ef4444"; // Red (Very High Risk)
      badgeBg = "rgba(239, 68, 68, 0.18)";
      levelLabel = analysis?.risk_level || "Very High";
    } else if (score >= 60) {
      accent = "#f97316"; // Orange (High Risk)
      badgeBg = "rgba(249, 115, 22, 0.18)";
      levelLabel = analysis?.risk_level || "High";
    } else if (score >= 30) {
      accent = "#eab308"; // Yellow (Medium Risk)
      badgeBg = "rgba(234, 179, 8, 0.18)";
      levelLabel = analysis?.risk_level || "Medium";
    }

    const topReasons = (analysis?.reasons || []).slice(0, 2);

    const host = document.createElement("div");
    host.id = BANNER_HOST_ID;
    host.style.cssText =
      "position:fixed;top:16px;right:16px;z-index:2147483647;max-width:360px;width:calc(100vw - 32px);pointer-events:auto;";

    const shadow = host.attachShadow({ mode: "closed" });
    shadow.innerHTML = `
      <style>
        .banner {
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          background: #0b1426;
          color: #e2e8f0;
          border: 1px solid ${accent};
          border-left: 4px solid ${accent};
          border-radius: 10px;
          box-shadow: 0 12px 30px rgba(0, 0, 0, 0.45);
          padding: 12px 14px;
          line-height: 1.4;
        }
        .header {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          margin-bottom: 6px;
        }
        .title-row {
          display: flex;
          align-items: center;
          gap: 8px;
        }
        .badge {
          background: ${badgeBg};
          color: ${accent};
          border: 1px solid ${accent};
          border-radius: 999px;
          padding: 2px 8px;
          font-size: 11px;
          font-weight: 700;
          letter-spacing: 0.02em;
        }
        .brand {
          font-size: 12px;
          font-weight: 600;
          color: #2dd4bf;
        }
        .close {
          background: transparent;
          border: none;
          color: #94a3b8;
          font-size: 18px;
          cursor: pointer;
          line-height: 1;
          padding: 0 2px;
        }
        .close:hover { color: #f8fafc; }
        .job {
          font-size: 12px;
          color: #f8fafc;
          font-weight: 600;
          margin-bottom: 4px;
        }
        ul {
          margin: 4px 0 6px 16px;
          padding: 0;
          font-size: 11.5px;
          color: #cbd5e1;
        }
        li { margin-bottom: 2px; }
        .note {
          font-size: 10.5px;
          color: #94a3b8;
        }
      </style>
      <div class="banner" role="alert">
        <div class="header">
          <div class="title-row">
            <span class="brand">Fake Careers AI</span>
            <span class="badge">${escapeHtml(levelLabel)} Risk · ${score}/100</span>
          </div>
          <button class="close" type="button" aria-label="Dismiss warning">&times;</button>
        </div>
        <div class="job">${escapeHtml(job.jobTitle || "This job posting")}${job.companyName ? ` — ${escapeHtml(job.companyName)}` : ""
      }</div>
        ${topReasons.length
        ? `<ul>${topReasons.map((r) => `<li>${escapeHtml(r)}</li>`).join("")}</ul>`
        : `<div class="note" style="margin-bottom:4px;">No major scam indicators detected.</div>`
      }
        <div class="note">Open the extension popup for full reasons or to report this job.</div>
      </div>
    `;

    shadow.querySelector(".close").addEventListener("click", () => {
      dismissedKey = cacheKey;
      removeBanner();
    });

    (document.body || document.documentElement).appendChild(host);
  }

  function runAnalysis({ forceRefresh = false } = {}) {
    const job = extractJobData();
    if (!job || !job.supported) {
      removeBanner();
      lastAnalyzedKey = null;
      return;
    }

    const cacheKey = buildCacheKey(job);
    if (!forceRefresh && cacheKey === lastAnalyzedKey) {
      return;
    }
    lastAnalyzedKey = cacheKey;

    try {
      chrome.runtime.sendMessage(
        {
          type: "ANALYZE_JOB",
          payload: job,
          cacheKey,
          forceRefresh,
        },
        (response) => {
          if (chrome.runtime.lastError || !response || !response.ok) {
            return;
          }
          renderWarningBanner(job, response.analysis, cacheKey);
        }
      );
    } catch {
      // Extension context may be invalidated after reload
    }
  }

  function scheduleAnalysis() {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => runAnalysis({ forceRefresh: false }), DEBOUNCE_MS);
  }

  chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
    if (!message || !message.type) return false;

    if (message.type === "EXTRACT_CURRENT_JOB") {
      const job = extractJobData();
      const cacheKey = job && job.supported ? buildCacheKey(job) : null;
      sendResponse({ ok: true, job, cacheKey });
      return false;
    }

    if (message.type === "RENDER_RESULT") {
      if (message.job && message.analysis) {
        const key = message.cacheKey || buildCacheKey(message.job);
        dismissedKey = null;
        renderWarningBanner(message.job, message.analysis, key);
      }
      sendResponse({ ok: true });
      return false;
    }

    return false;
  });

  // Initial debounced extraction
  scheduleAnalysis();

  // 1. Track SPA URL changes (Internshala, LinkedIn, Naukri, Indeed)
  setInterval(() => {
    if (window.location.href !== lastUrl) {
      lastUrl = window.location.href;
      lastAnalyzedKey = null;
      dismissedKey = null;
      scheduleAnalysis();
    }
  }, 800);

  // 2. Re-check on SPA route / active card switches with debouncing
  const observer = new MutationObserver(() => scheduleAnalysis());
  if (document.body) {
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["data-active", "class"],
    });
  }

  // 3. Broad click trigger for job cards / internship links
  document.addEventListener("click", (evt) => {
    if (
      evt.target.closest &&
      evt.target.closest(
        "[data-ufc-tab], [data-job-id], .job-card-container, .individual_internship, a[href*='job'], a[href*='internship']"
      )
    ) {
      scheduleAnalysis();
    }
  });
})();