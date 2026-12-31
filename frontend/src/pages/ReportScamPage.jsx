import React, { useState } from "react";
import { Flag } from "lucide-react";
import api, { getApiErrorMessage } from "../api/client";

export default function ReportScamPage() {
  const [form, setForm] = useState({
    company_name: "",
    job_title: "",
    job_url: "",
    contact_value: "",
    contact_type: "email",
    scam_category: "advance_fee",
    description: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [submitted, setSubmitted] = useState(null);

  const handleChange = (e) => {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitted(null);
    setSubmitting(true);
    try {
      const payload = {
        company_name: form.company_name.trim() || null,
        job_title: form.job_title.trim() || null,
        job_url: form.job_url.trim() || null,
        contact_value: form.contact_value.trim() || null,
        contact_type: form.contact_value.trim() ? form.contact_type : null,
        scam_category: form.scam_category,
        description: form.description.trim(),
      };
      const res = await api.post("/api/scam-reports", payload);
      setSubmitted(res.data);
      setForm({
        company_name: "",
        job_title: "",
        job_url: "",
        contact_value: "",
        contact_type: "email",
        scam_category: "advance_fee",
        description: "",
      });
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <h1>Report a Scam</h1>
        <p>
          Submit a suspicious job posting or recruiter. Reports start as <strong>pending</strong>{" "}
          until verified by an admin, and contacts/URLs are stored only as HMAC-SHA-256 hashes.
        </p>
      </div>

      {error && <div className="alert alert-error mb-2">{error}</div>}
      {submitted && (
        <div className="alert alert-success mb-2">
          <div>
            <strong>Report #{submitted.id} received (status: {submitted.status}).</strong>{" "}
            {submitted.message}{" "}
            {submitted.deduplicated && `(Total confirmations: ${submitted.report_count})`}
          </div>
        </div>
      )}

      <div className="card">
        <form onSubmit={handleSubmit} className="form-grid">
          <div className="form-row">
            <div className="field">
              <label htmlFor="company_name">Claimed Company Name</label>
              <input
                id="company_name"
                name="company_name"
                placeholder="e.g. Global QuickHire Solutions"
                value={form.company_name}
                onChange={handleChange}
              />
            </div>
            <div className="field">
              <label htmlFor="job_title">Job Title</label>
              <input
                id="job_title"
                name="job_title"
                placeholder="e.g. Work From Home Data Entry"
                value={form.job_title}
                onChange={handleChange}
              />
            </div>
          </div>

          <div className="field">
            <label htmlFor="job_url">Job / Application URL (HMAC-hashed on server)</label>
            <input
              id="job_url"
              name="job_url"
              placeholder="https://example.com/suspicious-job"
              value={form.job_url}
              onChange={handleChange}
            />
          </div>

          <div className="form-row">
            <div className="field">
              <label htmlFor="contact_type">Scammer Contact Type</label>
              <select
                id="contact_type"
                name="contact_type"
                value={form.contact_type}
                onChange={handleChange}
              >
                <option value="email">Email</option>
                <option value="phone">Phone</option>
                <option value="whatsapp">WhatsApp</option>
                <option value="telegram">Telegram</option>
                <option value="url">URL</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="contact_value">Contact Value (stored only as HMAC hash)</label>
              <input
                id="contact_value"
                name="contact_value"
                placeholder="e.g. scammer@gmail.com or +91-90000-00000"
                value={form.contact_value}
                onChange={handleChange}
              />
            </div>
          </div>

          <div className="field">
            <label htmlFor="scam_category">Scam Category *</label>
            <select
              id="scam_category"
              name="scam_category"
              value={form.scam_category}
              onChange={handleChange}
            >
              <option value="advance_fee">Advance / Registration Fee</option>
              <option value="phishing">Phishing / Fake Portal</option>
              <option value="fake_check">Fake Check / Equipment Purchase</option>
              <option value="impersonation">Company Impersonation</option>
              <option value="identity_theft">OTP / Bank / ID Theft</option>
              <option value="other">Other</option>
            </select>
          </div>

          <div className="field">
            <label htmlFor="description">What happened? (min 10 characters) *</label>
            <textarea
              id="description"
              name="description"
              required
              minLength={10}
              placeholder="Describe how the scammer contacted you, what they asked for, and any red flags..."
              value={form.description}
              onChange={handleChange}
            />
          </div>

          <div>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              <Flag size={18} />
              {submitting ? "Submitting Report..." : "Submit Scam Report"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
