import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, ClipboardList, ShieldAlert, Users } from "lucide-react";
import api, { getApiErrorMessage } from "../../api/client";

const RISK_COLORS = {
  Low: "#16a34a",
  Moderate: "#ca8a04",
  High: "#ea580c",
  "Very High": "#dc2626",
};

const REPORT_STATUS_COLORS = {
  pending: "#eab308",
  verified: "#16a34a",
  rejected: "#dc2626",
};

export default function AdminOverviewPage() {
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const res = await api.get("/api/admin/analytics");
        if (active) setAnalytics(res.data);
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
  }, []);

  const totals = analytics?.totals || {};
  const riskDist = analytics?.risk_distribution || [];
  const weeklyScans = analytics?.weekly_scans || [];
  const reportStatus = (analytics?.report_status_breakdown || []).filter((r) => r.count > 0);
  const alertSeverities = analytics?.alert_severity_breakdown || [];

  return (
    <div>
      <div className="page-header space-between">
        <div>
          <h1>Admin System Overview</h1>
          <p>Platform-wide analytics, moderation queue status, and detection metrics.</p>
        </div>
        <Link to="/admin/pending-reports" className="btn btn-primary">
          Review Pending Reports ({totals.pending_reports ?? 0})
        </Link>
      </div>

      {error && <div className="alert alert-error mb-2">{error}</div>}

      {/* Top KPI Cards */}
      <div className="grid-4 mb-2">
        <div className="card stat-card">
          <div>
            <div className="stat-label">Registered Users</div>
            <div className="stat-value">{loading ? "—" : totals.users ?? 0}</div>
          </div>
          <div className="stat-icon" style={{ background: "#e0f2fe", color: "#0284c7" }}>
            <Users size={20} />
          </div>
        </div>

        <div className="card stat-card">
          <div>
            <div className="stat-label">Total Job Scans</div>
            <div className="stat-value">{loading ? "—" : totals.job_scans ?? 0}</div>
            <div className="muted-sm">{totals.suspicious_scans ?? 0} suspicious (60+)</div>
          </div>
          <div className="stat-icon" style={{ background: "#ccfbf1", color: "#0f766e" }}>
            <AlertTriangle size={20} />
          </div>
        </div>

        <div className="card stat-card">
          <div>
            <div className="stat-label">Pending Reports</div>
            <div className="stat-value">{loading ? "—" : totals.pending_reports ?? 0}</div>
            <div className="muted-sm">{totals.verified_reports ?? 0} verified total</div>
          </div>
          <div className="stat-icon" style={{ background: "#fef9c3", color: "#ca8a04" }}>
            <ClipboardList size={20} />
          </div>
        </div>

        <div className="card stat-card">
          <div>
            <div className="stat-label">Active Alerts</div>
            <div className="stat-value">{loading ? "—" : totals.active_alerts ?? 0}</div>
            <div className="muted-sm">{totals.telegram_subscriptions ?? 0} Telegram subs</div>
          </div>
          <div className="stat-icon" style={{ background: "#fee2e2", color: "#dc2626" }}>
            <ShieldAlert size={20} />
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid-2 mb-2">
        <div className="card">
          <h2 className="card-title">System Weekly Scan Activity</h2>
          <div style={{ width: "100%", height: 250 }}>
            <ResponsiveContainer>
              <LineChart data={weeklyScans}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="day" fontSize={12} />
                <YAxis allowDecimals={false} fontSize={12} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="total" name="Total Scans" stroke="#0d9488" strokeWidth={2.5} />
                <Line type="monotone" dataKey="suspicious" name="Suspicious (60+)" stroke="#dc2626" strokeWidth={2.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h2 className="card-title">Risk Distribution Across All Scans</h2>
          <div style={{ width: "100%", height: 250 }}>
            <ResponsiveContainer>
              <BarChart data={riskDist}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="level" fontSize={12} />
                <YAxis allowDecimals={false} fontSize={12} />
                <Tooltip />
                <Bar dataKey="count" name="Scans" radius={[6, 6, 0, 0]}>
                  {riskDist.map((entry) => (
                    <Cell key={entry.level} fill={RISK_COLORS[entry.level] || "#0d9488"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h2 className="card-title">Scam Reports Moderation Status</h2>
          <div style={{ width: "100%", height: 240 }}>
            {reportStatus.length === 0 ? (
              <div className="empty-state">
                <p>No scam reports submitted yet.</p>
              </div>
            ) : (
              <ResponsiveContainer>
                <PieChart>
                  <Pie
                    data={reportStatus}
                    dataKey="count"
                    nameKey="status"
                    cx="50%"
                    cy="50%"
                    innerRadius={52}
                    outerRadius={82}
                    paddingAngle={3}
                  >
                    {reportStatus.map((entry) => (
                      <Cell
                        key={entry.status}
                        fill={REPORT_STATUS_COLORS[entry.status] || "#64748b"}
                      />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="card">
          <h2 className="card-title">Published Alert Severities</h2>
          <div style={{ width: "100%", height: 240 }}>
            <ResponsiveContainer>
              <BarChart data={alertSeverities}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="severity" fontSize={12} />
                <YAxis allowDecimals={false} fontSize={12} />
                <Tooltip />
                <Bar dataKey="count" name="Alerts" fill="#0b1426" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
