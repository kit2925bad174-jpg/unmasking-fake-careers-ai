/**
 * Generic site adapter for supported public job portals.
 * Extracts only visible job title, company name, description, salary,
 * recruiter email (if publicly shown), and application URL.
 * Clearly reports unsupported pages.
 */
(function () {
  "use strict";

  const EMAIL_REGEX = /[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/;

  const SUPPORTED_HOSTS = [
    { name: "linkedin", pattern: /(^|\.)linkedin\.com$/i, pathCheck: /\/jobs\//i },
    { name: "indeed", pattern: /(^|\.)indeed\.com$/i, pathCheck: /(viewjob|jobs)/i },
    { name: "glassdoor", pattern: /(^|\.)glassdoor\.com$/i, pathCheck: /\/(job-listing|Job)\//i },
    { name: "naukri", pattern: /(^|\.)naukri\.com$/i, pathCheck: /job-listings-/i },
    { name: "internshala", pattern: /(^|\.)internshala\.com$/i, pathCheck: /\/(internship|job)\/detail\//i },
  ];

  const SITE_SELECTORS = {
    linkedin: {
      title: [
        ".job-details-jobs-unified-top-card__job-title",
        ".jobs-unified-top-card__job-title",
        "h1.t-24",
      ],
      company: [
        ".job-details-jobs-unified-top-card__company-name",
        ".jobs-unified-top-card__company-name",
      ],
      description: [
        ".jobs-description__content",
        ".jobs-box__html-content",
        "#job-details",
      ],
      salary: [".job-details-jobs-unified-top-card__job-insight", ".salary-main-review-card"],
      apply: ["a.jobs-apply-button", "a[data-tracking-control-name*='apply']"],
    },
    indeed: {
      title: [
        "h1[data-testid='jobsearch-JobInfoHeader-title']",
        ".jobsearch-JobInfoHeader-title",
      ],
      company: [
        "[data-testid='inlineHeader-companyName']",
        ".jobsearch-CompanyInfoContainer a",
      ],
      description: ["#jobDescriptionText", ".jobsearch-jobDescriptionText"],
      salary: ["#salaryInfoAndJobType", "[data-testid='attribute_snippet_testid']"],
      apply: ["a#indeedApplyButton", "a[href*='apply']"],
    },
    glassdoor: {
      title: ["[data-test='job-title']", "h1[class*='JobDetails_jobTitle']"],
      company: ["[data-test='employer-name']", "[class*='EmployerProfile_employerName']"],
      description: ["[class*='JobDetails_jobDescription']", ".jobDescriptionContent"],
      salary: ["[data-test='detailSalary']", "[class*='SalaryEstimate']"],
      apply: ["a[data-test='applyButton']"],
    },
    naukri: {
      title: ["h1.styles_jd-header-title__rZwM1", "h1.jd-header-title", "h1"],
      company: [".styles_jd-header-comp-name__MvqAI a", ".jd-header-comp-name a"],
      description: [".styles_JDC__dang-inner-html__h0K4t", ".dang-inner-html"],
      salary: [".styles_jhc__salary__jdfEC", ".salary"],
      apply: ["a#apply-button", "a[href*='apply']"],
    },
    internshala: {
      title: [".heading_4_5.profile", "h1.heading_4_5"],
      company: [".heading_6.company_name a", ".company_name"],
      description: [".internship_details", ".detail_view"],
      salary: [".stipend", ".salary_container"],
      apply: ["a#apply_now_button", "a.btn-primary"],
    },
  };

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

  function pickVisibleText(selectors) {
    for (const sel of selectors || []) {
      const nodes = document.querySelectorAll(sel);
      for (const node of nodes) {
        if (isVisible(node)) {
          const text = (node.innerText || node.textContent || "").replace(/\s+/g, " ").trim();
          if (text) return text;
        }
      }
    }
    return "";
  }

  function pickVisibleHref(selectors) {
    for (const sel of selectors || []) {
      const nodes = document.querySelectorAll(sel);
      for (const node of nodes) {
        if (isVisible(node)) {
          const href = node.href || node.getAttribute("href");
          if (href && /^https?:\/\//i.test(href)) return href;
        }
      }
    }
    return window.location.href;
  }

  function detectSite() {
    const { hostname, pathname } = window.location;
    for (const entry of SUPPORTED_HOSTS) {
      if (entry.pattern.test(hostname) && entry.pathCheck.test(pathname)) {
        return entry.name;
      }
    }
    return null;
  }

  function extract() {
    const siteName = detectSite();
    if (!siteName) {
      return {
        supported: false,
        site: "unsupported",
        reason:
          "This page is not a supported job posting. Visit LinkedIn Jobs, Indeed, " +
          "Glassdoor, Naukri, Internshala, or the local demo job site.",
        url: window.location.href,
      };
    }

    const selectors = SITE_SELECTORS[siteName];
    const jobTitle = pickVisibleText(selectors.title);
    const companyName = pickVisibleText(selectors.company) || null;
    const description = pickVisibleText(selectors.description);
    const salary = pickVisibleText(selectors.salary) || null;
    const applicationUrl = pickVisibleHref(selectors.apply);

    if (!jobTitle || !description) {
      return {
        supported: false,
        site: siteName,
        reason:
          `Detected '${siteName}', but no visible job posting title and description were found on this view. ` +
          "Open a specific job detail page and try again.",
        url: window.location.href,
      };
    }

    // Extract recruiter email ONLY if visibly displayed inside the job description
    const emailMatch = description.match(EMAIL_REGEX);
    const recruiterEmail = emailMatch ? emailMatch[0] : null;

    return {
      supported: true,
      site: siteName,
      jobTitle,
      companyName,
      description: description.slice(0, 15000),
      salary,
      recruiterEmail,
      applicationUrl,
      pageUrl: window.location.href,
    };
  }

  window.UFCSiteAdapters = window.UFCSiteAdapters || {};
  window.UFCSiteAdapters.generic = { name: "generic", detectSite, extract };
})();
