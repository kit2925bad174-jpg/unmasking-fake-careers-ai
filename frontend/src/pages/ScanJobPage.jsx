import React, { useState } from "react";
import { Building2, Link2, Mail, SearchCheck, UserCheck } from "lucide-react";
import api, { getApiErrorMessage } from "../api/client";
import { ScoreGauge, StatusBadge } from "../components/RiskBadge";

export default function ScanJobPage() {
  const [form, setForm] = useState({
    job_title: "",
    company_name: "",
    job_description: "",
    job_url: "",
    company_website: "",
    recruiter_email: "",
    recruiter_phone: "",
    recruiter_linkedin: "",
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  const handleChange = (e) => {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const payload = {
        job_title: form.job_title.trim() || null,
        company_name: form.company_name.trim() || null,
        job_description: form.job_description.trim(),
        job_url: form.job_url.trim() || null,
        company_website: form.company_website.trim() || null,
        recruiter_email: form.recruiter_email.trim() || null,
        recruiter_phone: form.recruiter_phone.trim() || null,
        recruiter_linkedin: form.recruiter_linkedin.trim() || null,
      };
      const res = await api.post("/api/analyze-job", payload);
      setResult(res.data);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <h1>Scan a Job Posting</h1>
        <p>
          Analyze a job description along with optional company website, application URL, and
          recruiter details for an explainable 0–100 risk score.
        </p>
      </div>

      {error && <div className="alert alert-error mb-2">{error}</div>}

      <div className="card mb-2">
        <form onSubmit={handleSubmit} className="form-grid">
          <div className="form-row">
            <div className="field">
              <label htmlFor="job_title">Job Title</label>
              <input
                id="job_title"
                name="job_title"
                placeholder="e.g. Junior Software Engineer"
                value={form.job_title}
                onChange={handleChange}
              />
            </div>
            <div className="field">
              <label htmlFor="company_name">Company Name</label>
              <input
                id="company_name"
                name="company_name"
                placeholder="e.g. Acme Cloud Technologies"
                value={form.company_name}
                onChange={handleChange}
              />
            </div>
          </div>

          <div className="field">
            <label htmlFor="job_description">Job Description *</label>
            <textarea
              id="job_description"
              name="job_description"
              required
              minLength={5}
              placeholder="Paste the full job posting description, requirements, and any payment/interview instructions..."
              value={form.job_description}
              onChange={handleChange}
            />
          </div>

          <div className="form-row">
            <div className="field">
              <label htmlFor="job_url">Application / Job URL</label>
              <input
                id="job_url"
                name="job_url"
                placeholder="https://careers.company.com/job/123"
                value={form.job_url}
                onChange={handleChange}
              />
            </div>
            <div className="field">
              <label htmlFor="company_website">Company Official Website</label>
              <input
                id="company_website"
                name="company_website"
                placeholder="https://company.com"
                value={form.company_website}
                onChange={handleChange}
              />
            </div>
          </div>

          <div className="form-row">
            <div className="field">
              <label htmlFor="recruiter_email">Recruiter Email</label>
              <input
                id="recruiter_email"
                name="recruiter_email"
                type="email"
                placeholder="recruiter@company.com"
                value={form.recruiter_email}
                onChange={handleChange}
              />
            </div>
            <div className="field">
              <label htmlFor="recruiter_phone">Recruiter Phone (HMAC-hashed)</label>
              <input
                id="recruiter_phone"
                name="recruiter_phone"
                placeholder="+1-555-0100"
                value={form.recruiter_phone}
                onChange={handleChange}
              />
            </div>
          </div>

          <div className="field">
            <label htmlFor="recruiter_linkedin">Recruiter LinkedIn URL</label>
            <input
              id="recruiter_linkedin"
              name="recruiter_linkedin"
              placeholder="https://www.linkedin.com/in/recruiter-name"
              value={form.recruiter_linkedin}
              onChange={handleChange}
            />
          </div>

          <div>
            <button type="submit" className="btn btn-primary" disabled={loading}>
              <SearchCheck size={18} />
              {loading ? "Analyzing Job..." : "Analyze Job Posting"}
            </button>
          </div>
        </form>
      </div>

      {result && (
        <div className="form-grid">
          <ScoreGauge
            score={result.risk_score}
            level={result.risk_level}
            subtitle={`Scan #${result.scan_id} saved to your history.`}
          />

          <div className="card">
            <h2 className="card-title">Reasons &amp; Detected Signals</h2>
            <ul className="reason-list">
              {(result.reasons || []).map((reason, idx) => (
                <li key={idx}>{reason}</li>
              ))}
            </ul>
          </div>

          <div className="grid-3">
            {/* URL Check */}
            <div className="card">
              <div className="row-inline mb-2">
                <Link2 size={18} color="#0d9488" />
                <h3 className="card-title" style={{ marginBottom: 0 }}>URL Check</h3>
              </div>
              {result.url_analysis ? (
                <div className="form-grid" style={{ gap: 8 }}>
                  <div className="space-between">
                    <span className="muted-sm">URL Risk</span>
                    <strong>{result.url_analysis.risk_score}/100 ({result.url_analysis.risk_level})</strong>
                  </div>
                  <div className="space-between">
                    <span className="muted-sm">HTTPS</span>
                    <span>{result.url_analysis.uses_https ? "Yes" : "No"}</span>
                  </div>
                  <div className="space-between">
                    <span className="muted-sm">Domain</span>
                    <span>{result.url_analysis.registrable_domain || "—"}</span>
                  </div>
                  <p className="muted-sm">{result.url_analysis.ssrf_note}</p>
                </div>
              ) : (
                <p className="muted-sm">No job URL was provided.</p>
              )}
            </div>

            {/* Company Check */}
            <div className="card">
              <div className="row-inline mb-2">
                <Building2 size={18} color="#0d9488" />
                <h3 className="card-title" style={{ marginBottom: 0 }}>Company Check</h3>
              </div>
              {result.company_verification ? (
                <div className="form-grid" style={{ gap: 8 }}>
                  <div className="space-between">
                    <span className="muted-sm">Status</span>
                    <StatusBadge status={result.company_verification.verification_status} />
                  </div>
                  <div className="space-between">
                    <span className="muted-sm">Domain</span>
                    <span>{result.company_verification.domain || "—"}</span>
                  </div>
                  <p className="muted-sm">{result.company_verification.note}</p>
                </div>
              ) : (
                <p className="muted-sm">No company name was provided.</p>
              )}
            </div>

            {/* Recruiter Check */}
            <div className="card">
              <div className="row-inline mb-2">
                <UserCheck size={18} color="#0d9488" />
                <h3 className="card-title" style={{ marginBottom: 0 }}>Recruiter Check</h3>
              </div>
              {result.recruiter_verification ? (
                <div className="form-grid" style={{ gap: 8 }}>
                  <div className="space-between">
                    <span className="muted-sm">Status</span>
                    <StatusBadge status={result.recruiter_verification.verification_status} />
                  </div>
                  <div className="space-between">
                    <span className="muted-sm">Free Email?</span>
                    <span>
                      <Mail size={13} style={{ verticalAlign: "middle", marginRight: 4 }} />
                      {result.recruiter_verification.is_free_email_provider ? "Yes" : "No"}
                    </span>
                  </div>
                  <div className="space-between">
                    <span className="muted-sm">Domain Match</span>
                    <span>
                      {result.recruiter_verification.domain_matches_company === null
                        ? "N/A"
                        : result.recruiter_verification.domain_matches_company
                        ? "Matches"
                        : "Mismatch"}
                    </span>
                  </div>
                </div>
              ) : (
                <p className="muted-sm">No recruiter contact details were provided.</p>
              )}
            </div>
          </div>

          <div className="alert alert-info">{result.disclaimer}</div>
        </div>
      )}
    </div>
  );
}
