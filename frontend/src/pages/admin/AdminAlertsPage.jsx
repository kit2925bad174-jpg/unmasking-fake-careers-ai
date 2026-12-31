import React, { useCallback, useEffect, useState } from "react";
import { Megaphone, Power } from "lucide-react";
import api, { getApiErrorMessage } from "../../api/client";
import { StatusBadge } from "../../components/RiskBadge";

export default function AdminAlertsPage() {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState("");

  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [severity, setSeverity] = useState("high");
  const [affectedCompany, setAffectedCompany] = useState("");
  const [scamCategory, setScamCategory] = useState("advance_fee");
  const [creating, setCreating] = useState(false);

  const loadAlerts = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/api/admin/community-alerts");
      setAlerts(res.data?.items || []);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAlerts();
  }, [loadAlerts]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setCreating(true);
    setError("");
    setFeedback("");
    try {
      const res = await api.post("/api/admin/community-alerts", {
        title: title.trim(),
        summary: summary.trim(),
        severity,
        affected_company: affectedCompany.trim() || null,
        scam_category: scamCategory,
        notify_users: true,
      });
      setFeedback(`Published alert #${res.data.id} and notified ${res.data.users_notified} user(s).`);
      setTitle("");
      setSummary("");
      setAffectedCompany("");
      await loadAlerts();
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setCreating(false);
    }
  };

  const toggleActive = async (alert) => {
    setError("");
    try {
      await api.patch(`/api/admin/community-alerts/${alert.id}`, {
        is_active: !alert.is_active,
      });
      setAlerts((prev) =>
        prev.map((a) => (a.id === alert.id ? { ...a, is_active: !a.is_active } : a))
      );
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  return (
    <div>
      <div className="page-header">
        <h1>Verified Alerts Management</h1>
        <p>Publish new community scam alerts or activate/deactivate existing advisories.</p>
      </div>

      {error && <div className="alert alert-error mb-2">{error}</div>}
      {feedback && <div className="alert alert-success mb-2">{feedback}</div>}

      <div className="card mb-2">
        <h2 className="card-title">Publish New Community Alert</h2>
        <form onSubmit={handleCreate} className="form-grid">
          <div className="form-row">
            <div className="field">
              <label htmlFor="title">Alert Title *</label>
              <input
                id="title"
                required
                minLength={5}
                placeholder="e.g. Fake Campus Internship Fee Scam"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="severity">Severity *</label>
              <select
                id="severity"
                value={severity}
                onChange={(e) => setSeverity(e.target.value)}
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </div>
          </div>

          <div className="form-row">
            <div className="field">
              <label htmlFor="affectedCompany">Affected Company (optional)</label>
              <input
                id="affectedCompany"
                placeholder="e.g. Global QuickHire"
                value={affectedCompany}
                onChange={(e) => setAffectedCompany(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="scamCategory">Scam Category</label>
              <select
                id="scamCategory"
                value={scamCategory}
                onChange={(e) => setScamCategory(e.target.value)}
              >
                <option value="advance_fee">Advance Fee</option>
                <option value="phishing">Phishing</option>
                <option value="fake_check">Fake Check</option>
                <option value="impersonation">Impersonation</option>
                <option value="identity_theft">Identity Theft</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>

          <div className="field">
            <label htmlFor="summary">Alert Summary *</label>
            <textarea
              id="summary"
              required
              minLength={10}
              style={{ minHeight: 85 }}
              placeholder="Explain the scam pattern and how students should stay safe..."
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
            />
          </div>

          <div>
            <button type="submit" className="btn btn-primary" disabled={creating}>
              <Megaphone size={17} />
              {creating ? "Publishing..." : "Publish Alert & Notify Users"}
            </button>
          </div>
        </form>
      </div>

      <div className="card">
        <h2 className="card-title">All Community Alerts ({alerts.length})</h2>
        {loading ? (
          <p className="muted">Loading alerts...</p>
        ) : alerts.length === 0 ? (
          <div className="empty-state">
            <p>No alerts published yet.</p>
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Title</th>
                  <th>Severity</th>
                  <th>Company</th>
                  <th>Status</th>
                  <th>Published</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {alerts.map((a) => (
                  <tr key={a.id}>
                    <td>
                      <strong>{a.title}</strong>
                      <div className="muted-sm">{a.summary.slice(0, 90)}{a.summary.length > 90 ? "…" : ""}</div>
                    </td>
                    <td><StatusBadge status={a.severity} /></td>
                    <td>{a.affected_company || "—"}</td>
                    <td>
                      <span className={`badge ${a.is_active ? "badge-low" : "badge-neutral"}`}>
                        {a.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td className="muted-sm">{new Date(a.published_at).toLocaleDateString()}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-outline btn-sm"
                        onClick={() => toggleActive(a)}
                      >
                        <Power size={14} /> {a.is_active ? "Deactivate" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
