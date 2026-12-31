import React, { useEffect, useState } from "react";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import api, { getApiErrorMessage } from "../api/client";
import { StatusBadge } from "../components/RiskBadge";

export default function CommunityAlertsPage() {
  const [alerts, setAlerts] = useState([]);
  const [verifiedReports, setVerifiedReports] = useState([]);
  const [severityFilter, setSeverityFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const alertParams = severityFilter ? { severity: severityFilter } : {};
        const [alertsRes, reportsRes] = await Promise.all([
          api.get("/api/community-alerts", { params: alertParams }),
          api.get("/api/scam-reports", { params: { status: "verified", limit: 50 } }),
        ]);
        if (!active) return;
        setAlerts(alertsRes.data?.items || []);
        setVerifiedReports(reportsRes.data?.items || []);
      } catch (err) {
        if (active) setError(getApiErrorMessage(err));
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [severityFilter]);

  return (
    <div>
      <div className="page-header space-between">
        <div>
          <h1>Community Alerts &amp; Verified Reports</h1>
          <p>Only admin-verified scam reports and published community advisories are shown here.</p>
        </div>
        <div className="field" style={{ minWidth: 180 }}>
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            aria-label="Filter alerts by severity"
          >
            <option value="">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>
      </div>

      {error && <div className="alert alert-error mb-2">{error}</div>}

      <div className="card mb-2">
        <div className="row-inline mb-2">
          <ShieldAlert size={18} color="#dc2626" />
          <h2 className="card-title" style={{ marginBottom: 0 }}>Published Community Alerts</h2>
        </div>

        {loading ? (
          <p className="muted">Loading alerts...</p>
        ) : alerts.length === 0 ? (
          <div className="empty-state">
            <p>No active community alerts at this time.</p>
          </div>
        ) : (
          <div className="form-grid">
            {alerts.map((a) => (
              <div
                key={a.id}
                style={{
                  padding: "14px 16px",
                  borderRadius: 10,
                  border: "1px solid #e2e8f0",
                  background: "#f8fafc",
                }}
              >
                <div className="space-between" style={{ marginBottom: 6 }}>
                  <strong>{a.title}</strong>
                  <StatusBadge status={a.severity} />
                </div>
                <p style={{ fontSize: 13.5, color: "#334155", marginBottom: 6 }}>{a.summary}</p>
                <div className="row-inline muted-sm">
                  {a.affected_company && <span>Target: {a.affected_company}</span>}
                  {a.scam_category && <span>Category: {a.scam_category}</span>}
                  <span>Published: {new Date(a.published_at).toLocaleDateString()}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card">
        <div className="row-inline mb-2">
          <ShieldCheck size={18} color="#0d9488" />
          <h2 className="card-title" style={{ marginBottom: 0 }}>Verified Scam Reports</h2>
        </div>

        {loading ? (
          <p className="muted">Loading verified reports...</p>
        ) : verifiedReports.length === 0 ? (
          <div className="empty-state">
            <p>No verified scam reports match right now.</p>
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Company / Role</th>
                  <th>Category</th>
                  <th>Description</th>
                  <th>Confirmations</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {verifiedReports.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{r.company_name || "Unspecified"}</div>
                      <div className="muted-sm">{r.job_title || "—"}</div>
                    </td>
                    <td>{r.scam_category}</td>
                    <td style={{ maxWidth: 360 }}>{r.description}</td>
                    <td><strong>{r.report_count}</strong></td>
                    <td><StatusBadge status={r.status} /></td>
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
