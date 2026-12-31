/**
 * Site adapter for the local demo-job-site/index.html test page.
 * Extracts only visible job fields from the currently active job posting card.
 */
(function () {
  "use strict";

  const EMAIL_REGEX = /[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/;

  function isVisible(el) {
    if (!el) return false;
    const style = window.getComputedStyle(el);
    return (
      style.display !== "none" &&
      style.visibility !== "hidden" &&
      style.opacity !== "0" &&
      el.offsetParent !== null
    );
  }

  function cleanText(el) {
    if (!el || !isVisible(el)) return "";
    return (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
  }

  function matches() {
    return Boolean(
      document.querySelector('[data-ufc-site="demo-job-board"]') ||
        window.location.href.toLowerCase().includes("demo-job-site")
    );
  }

  function extract() {
    if (!matches()) {
      return null;
    }

    const activeCard =
      document.querySelector('[data-ufc-job-card][data-active="true"]') ||
      document.querySelector('[data-ufc-job-card].active') ||
      Array.from(document.querySelectorAll("[data-ufc-job-card]")).find(isVisible);

    if (!activeCard || !isVisible(activeCard)) {
      return {
        supported: false,
        site: "demo-job-site",
        reason: "No visible demo job posting is currently selected.",
        url: window.location.href,
      };
    }

    const jobTitle = cleanText(activeCard.querySelector("[data-ufc-title]"));
    const companyName = cleanText(activeCard.querySelector("[data-ufc-company]"));
    const description = cleanText(activeCard.querySelector("[data-ufc-description]"));
    const salary = cleanText(activeCard.querySelector("[data-ufc-salary]")) || null;

    const emailEl = activeCard.querySelector("[data-ufc-recruiter-email]");
    let recruiterEmail = cleanText(emailEl) || null;
    if (!recruiterEmail && description) {
      const match = description.match(EMAIL_REGEX);
      recruiterEmail = match ? match[0] : null;
    }

    const applyLink = activeCard.querySelector("a[data-ufc-apply-url]");
    let applicationUrl = window.location.href;
    if (applyLink && isVisible(applyLink)) {
      applicationUrl = applyLink.getAttribute("href") || applyLink.href || window.location.href;
    }

    if (!jobTitle || !description) {
      return {
        supported: false,
        site: "demo-job-site",
        reason: "Active demo job card is missing visible title or description.",
        url: window.location.href,
      };
    }

    return {
      supported: true,
      site: "demo-job-site",
      jobTitle,
      companyName: companyName || null,
      description,
      salary,
      recruiterEmail,
      applicationUrl,
      pageUrl: window.location.href,
    };
  }

  window.UFCSiteAdapters = window.UFCSiteAdapters || {};
  window.UFCSiteAdapters.demoSite = { name: "demo-job-site", matches, extract };
})();
