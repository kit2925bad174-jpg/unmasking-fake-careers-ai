import React, { useState } from "react";
import { MessageSquareWarning } from "lucide-react";
import api, { getApiErrorMessage } from "../api/client";
import { RiskBadge, ScoreGauge } from "../components/RiskBadge";

export default function MessageAnalyzerPage() {
  const [message, setMessage] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [senderContact, setSenderContact] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.post("/api/analyze-message", {
        message: message.trim(),
        company_name: companyName.trim() || null,
        sender_contact: senderContact.trim() || null,
      });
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
        <h1>Message Analyzer</h1>
        <p>
          Paste suspicious WhatsApp, SMS, Telegram, or email recruitment messages to detect fee
          requests, OTP/banking asks, urgency pressure, and embedded links.
        </p>
      </div>

      {error && <div className="alert alert-error mb-2">{error}</div>}

      <div className="card mb-2">
        <form onSubmit={handleSubmit} className="form-grid">
          <div className="field">
            <label htmlFor="message">Pasted Message *</label>
            <textarea
              id="message"
              required
              placeholder="Paste the WhatsApp, SMS, or Telegram message here..."
              value={message}
              onChange={(e) => setMessage(e.target.value)}
            />
          </div>

          <div className="form-row">
            <div className="field">
              <label htmlFor="companyName">Claimed Company (optional)</label>
              <input
                id="companyName"
                placeholder="e.g. Global QuickHire"
                value={companyName}
                onChange={(e) => setCompanyName(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="senderContact">Sender Phone / Email (optional, HMAC-hashed)</label>
              <input
                id="senderContact"
                placeholder="e.g. +91-98765-43210 or hr@gmail.com"
                value={senderContact}
                onChange={(e) => setSenderContact(e.target.value)}
              />
            </div>
          </div>

          <div>
            <button type="submit" className="btn btn-primary" disabled={loading}>
              <MessageSquareWarning size={18} />
              {loading ? "Analyzing Message..." : "Analyze Message"}
            </button>
          </div>
        </form>
      </div>

      {result && (
        <div className="form-grid">
          <ScoreGauge
            score={result.risk_score}
            level={result.risk_level}
            subtitle={result.message_analysis?.summary}
          />

          <div className="card">
            <h2 className="card-title">Detected Indicators</h2>
            <ul className="reason-list">
              {(result.reasons || []).map((reason, idx) => (
                <li key={idx}>{reason}</li>
              ))}
            </ul>
          </div>

          {result.message_analysis?.embedded_urls?.length > 0 && (
            <div className="card">
              <h2 className="card-title">Embedded URLs Found</h2>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>URL</th>
                      <th>Domain</th>
                      <th>HTTPS</th>
                      <th>Risk</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.message_analysis.embedded_urls.map((u, idx) => (
                      <tr key={idx}>
                        <td style={{ wordBreak: "break-all" }}>{u.url}</td>
                        <td>{u.registrable_domain || "—"}</td>
                        <td>{u.uses_https ? "Yes" : "No"}</td>
                        <td>
                          <RiskBadge score={u.risk_score} level={u.risk_level} /> ({u.risk_score}/100)
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div className="alert alert-info">{result.disclaimer}</div>
        </div>
      )}
    </div>
  );
}
