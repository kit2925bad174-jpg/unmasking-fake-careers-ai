import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import api, { getApiErrorMessage } from "../../api/client";
import { StatusBadge } from "../../components/RiskBadge";

export default function PendingReportsPage() {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState("");
  const [activeReport, setActiveReport] = useState(null);
  const [actionMode, setActionMode] = useState("verify"); // "verify" | "reject"
  const [alertTitle, setAlertTitle] = useState("");
  const [riskLevel, setRiskLevel] = useState("high");
  const [adminNotes, setAdminNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadPending = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/api/admin/pending-reports");
      setReports(res.data?.items || []);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadPending();
  }, [loadPending]);

  const openModal = (report, mode) => {
    setActiveReport(report);
    setActionMode(mode);
    setAlertTitle(
      mode === "verify"
        ? `Verified Scam Alert: ${report.company_name || report.job_title || `Report #${report.id}`}`
        : ""
    );
    setRiskLevel("high");
    setAdminNotes("");
    setFeedback("");
    setError("");
  };

  const handleSubmitModeration = async (e) => {
    e.preventDefault();
    if (!activeReport) return;
    setSubmitting(true);
    setError("");
    try {
      if (actionMode === "verify") {
        const res = await api.post(`/api/admin/verify-report/${activeReport.id}`, {
          alert_title: alertTitle.trim(),
          risk_level: riskLevel,
          admin_notes: adminNotes.trim() || null,
          notify_users: true,
        });
        setFeedback(
          `Report #${activeReport.id} verified. CommunityAlert #${res.data.alert.id} published and ${res.data.users_notified} user(s) notified.`
        );
      } else {
        await api.post(`/api/admin/reject-report/${activeReport.id}`, {
          admin_notes: adminNotes.trim() || null,
        });
        setFeedback(`Report #${activeReport.id} rejected.`);
      }
      setActiveReport(null);
      await loadPending();
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <div className="page-header space-between">
        <div>
          <h1>Pending Scam Reports Queue</h1>
          <p>Review evidence and duplicate indicators before publishing a Community Alert.</p>
        </div>
        <span className="badge badge-moderate">{reports.length} Pending</span>
      </div>

      {error && <div className="alert alert-error mb-2">{error}</div>}
      {feedback && <div className="alert alert-success mb-2">{feedback}</div>}

      {/* Inline Moderation Form when a report is selected */}
      {activeReport && (
        <div className="card mb-2" style={{ borderColor: actionMode === "verify" ? "#0d9488" : "#dc2626" }}>
          <h2 className="card-title">
            {actionMode === "verify"
              ? `Verify Report #${activeReport.id} & Publish Alert`
              : `Reject Report #${activeReport.id}`}
          </h2>

          <form onSubmit={handleSubmitModeration} className="form-grid">
            {actionMode === "verify" && (
              <div className="form-row">
                <div className="field">
                  <label htmlFor="alertTitle">Custom Community Alert Title *</label>
                  <input
                    id="alertTitle"
                    required
                    minLength={5}
                    value={alertTitle}
                    onChange={(e) => setAlertTitle(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label htmlFor="riskLevel">Alert Risk / Severity Level *</label>
                  <select
                    id="riskLevel"
                    value={riskLevel}
                    onChange={(e) => setRiskLevel(e.target.value)}
                  >
                    <option value="low">Low</option>
                    <option value="medium">Moderate / Medium</option>
                    <option value="high">High</option>
                    <option value="critical">Very High / Critical</option>
                  </select>
                </div>
              </div>
            )}

            <div className="field">
              <label htmlFor="adminNotes">Admin Notes (optional)</label>
              <textarea
                id="adminNotes"
                style={{ minHeight: 80 }}
                placeholder="Document verification reasoning or rejection cause..."
                value={adminNotes}
                onChange={(e) => setAdminNotes(e.target.value)}
              />
            </div>

            <div className="row-inline">
              <button
                type="submit"
                className={`btn btn-sm ${actionMode === "verify" ? "btn-primary" : "btn-danger-outline"}`}
                disabled={submitting}
              >
                {submitting
                  ? "Processing..."
                  : actionMode === "verify"
                  ? "Confirm Verify & Publish Alert"
                  : "Confirm Reject Report"}
              </button>
              <button
                type="button"
                className="btn btn-outline btn-sm"
                onClick={() => setActiveReport(null)}
              >
                Cancel
              </button>
            </div>
          </form>
        </div>
      )}

      {loading ? (
        <div className="card"><p className="muted">Loading pending reports...</p></div>
      ) : reports.length === 0 ? (
        <div className="card empty-state">
          <p>No pending scam reports in the queue.</p>
        </div>
      ) : (
        <div className="form-grid">
          {reports.map((r) => {
            const dup = r.duplicate_indicators || {};
            return (
              <div key={r.id} className="card">
                <div className="space-between" style={{ marginBottom: 8 }}>
                  <div>
                    <strong style={{ fontSize: 16 }}>
                      #{r.id} · {r.company_name || "Unspecified Company"}
                    </strong>
                    <span className="muted-sm" style={{ marginLeft: 10 }}>
                      {r.job_title || "No job title"}
                    </span>
                  </div>
                  <div className="row-inline">
                    <span className="badge badge-teal">{r.scam_category}</span>
                    <StatusBadge status={r.status} />
                  </div>
                </div>

                <p style={{ fontSize: 14, color: "#334155", marginBottom: 12 }}>{r.description}</p>

                {/* Duplicate & Evidence Summary */}
                <div
                  style={{
                    background: "#f8fafc",
                    border: "1px solid #e2e8f0",
                    borderRadius: 8,
                    padding: "10px 12px",
                    marginBottom: 12,
                    fontSize: 12.5,
                  }}
                >
                  <div className="row-inline" style={{ gap: 16 }}>
                    <span><strong>Confirmations:</strong> {dup.confirmations ?? r.report_count}</span>
                    <span><strong>Matching Job Scans:</strong> {dup.matching_job_scans ?? 0}</span>
                    <span><strong>Related Reports:</strong> {dup.related_reports ?? 0}</span>
                    <span><strong>Contact Type:</strong> {r.contact_type || "none"}</span>
                    <span><strong>Hashed URL:</strong> {dup.has_hashed_url ? "Yes" : "No"}</span>
                    <span><strong>Hashed Contact:</strong> {dup.has_hashed_contact ? "Yes" : "No"}</span>
                  </div>
                  {r.evidence_urls?.length > 0 && (
                    <div className="mt-1 muted-sm">
                      <strong>Evidence URLs:</strong> {r.evidence_urls.join(", ")}
                    </div>
                  )}
                </div>

                <div className="space-between">
                  <span className="muted-sm">
                    Submitted: {new Date(r.created_at).toLocaleString()}
                  </span>
                  <div className="row-inline">
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => openModal(r, "verify")}
                    >
                      <CheckCircle2 size={15} /> Verify &amp; Publish
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger-outline btn-sm"
                      onClick={() => openModal(r, "reject")}
                    >
                      <XCircle size={15} /> Reject
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
