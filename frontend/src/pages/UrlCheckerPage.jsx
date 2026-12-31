import React, { useState } from "react";
import { Link2 } from "lucide-react";
import api, { getApiErrorMessage } from "../api/client";
import { RiskBadge, ScoreGauge } from "../components/RiskBadge";

export default function UrlCheckerPage() {
  const [url, setUrl] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.post("/api/analyze-url", {
        url: url.trim(),
        company_name: companyName.trim() || null,
      });
      setResult(res.data);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const ua = result?.url_analysis;

  return (
    <div>
      <div className="page-header">
        <h1>SSRF-Safe URL Checker</h1>
        <p>
          Statically inspect job application links for IP-based URLs, shorteners, suspicious
          characters, excessive subdomains, HTTPS usage, and company-domain mismatch.
        </p>
      </div>

      {error && <div className="alert alert-error mb-2">{error}</div>}

      <div className="card mb-2">
        <form onSubmit={handleSubmit} className="form-grid">
          <div className="form-row">
            <div className="field">
              <label htmlFor="url">Job or Application URL *</label>
              <input
                id="url"
                required
                placeholder="https://careers.example.com/apply"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="companyName">Claimed Company Name (optional)</label>
              <input
                id="companyName"
                placeholder="e.g. Google"
                value={companyName}
                onChange={(e) => setCompanyName(e.target.value)}
              />
            </div>
          </div>
          <div>
            <button type="submit" className="btn btn-primary" disabled={loading}>
              <Link2 size={18} />
              {loading ? "Inspecting URL..." : "Inspect URL"}
            </button>
          </div>
        </form>
      </div>

      {result && ua && (
        <div className="form-grid">
          <ScoreGauge score={result.risk_score} level={result.risk_level} subtitle={ua.ssrf_note} />

          <div className="grid-2">
            <div className="card">
              <h2 className="card-title">Technical Breakdown</h2>
              <div className="form-grid" style={{ gap: 8 }}>
                <div className="space-between">
                  <span className="muted-sm">Valid Syntax</span>
                  <strong>{ua.is_valid ? "Yes" : "No"}</strong>
                </div>
                <div className="space-between">
                  <span className="muted-sm">Hostname</span>
                  <span>{ua.hostname || "—"}</span>
                </div>
                <div className="space-between">
                  <span className="muted-sm">Registrable Domain</span>
                  <span>{ua.registrable_domain || "—"}</span>
                </div>
                <div className="space-between">
                  <span className="muted-sm">Uses HTTPS</span>
                  <span>{ua.uses_https ? "Yes" : "No"}</span>
                </div>
                <div className="space-between">
                  <span className="muted-sm">IP-Based URL</span>
                  <span>{ua.is_ip_url ? "Yes" : "No"}</span>
                </div>
                <div className="space-between">
                  <span className="muted-sm">Shortened URL</span>
                  <span>{ua.is_shortened ? "Yes" : "No"}</span>
                </div>
                <div className="space-between">
                  <span className="muted-sm">SSRF Blocked</span>
                  <span>{ua.ssrf_blocked ? "Yes (Private/Internal)" : "No"}</span>
                </div>
                <div className="space-between">
                  <span className="muted-sm">Company Domain Match</span>
                  <span>
                    {ua.domain_matches_company === null
                      ? "Not checked"
                      : ua.domain_matches_company
                      ? "Matches"
                      : "Mismatch"}
                  </span>
                </div>
              </div>
            </div>

            <div className="card">
              <h2 className="card-title">Flags Detected</h2>
              {ua.flags?.length > 0 ? (
                <ul className="reason-list">
                  {ua.flags.map((f, idx) => (
                    <li key={idx}>
                      <div className="space-between" style={{ marginBottom: 4 }}>
                        <strong>{f.code}</strong>
                        <RiskBadge level={f.severity} />
                      </div>
                      <span>{f.detail}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="muted-sm">No suspicious lexical patterns detected in this URL.</p>
              )}
            </div>
          </div>

          <div className="alert alert-info">{result.disclaimer}</div>
        </div>
      )}
    </div>
  );
}
