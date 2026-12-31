import React, { useEffect, useMemo, useState } from "react";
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
import { AlertTriangle, BellRing, FileWarning, SearchCheck } from "lucide-react";
import api, { getApiErrorMessage } from "../api/client";
import { RiskBadge } from "../components/RiskBadge";

const RISK_COLORS = {
  Low: "#16a34a",
  Moderate: "#ca8a04",
  High: "#ea580c",
  "Very High": "#dc2626",
};

function buildWeeklySeries(scans) {
  const days = [];
  const now = new Date();
  for (let i = 6; i >= 0; i--) {
    const d = new Date(now);
    d.setDate(now.getDate() - i);
    const key = d.toISOString().slice(0, 10);
    const label = d.toLocaleDateString(undefined, { weekday: "short" });
    days.push({ key, day: label, total: 0, suspicious: 0 });
  }
  const indexByKey = Object.fromEntries(days.map((item, idx) => [item.key, idx]));
  for (const scan of scans) {
    const key = (scan.created_at || "").slice(0, 10);
    const idx = indexByKey[key];
    if (idx !== undefined) {
      days[idx].total += 1;
      if (Number(scan.risk_score || 0) >= 60) {
        days[idx].suspicious += 1;
      }
    }
  }
  return days;
}

export default function DashboardOverview() {
  const [scans, setScans] = useState([]);
  const [verifiedReportsTotal, setVerifiedReportsTotal] = useState(0);
  const [alertsTotal, setAlertsTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const [histRes, repRes, alertRes] = await Promise.all([
          api.get("/api/scan-history", { params: { scan_type: "jobs", limit: 100 } }),
          api.get("/api/scam-reports", { params: { status: "verified", limit: 1 } }),
          api.get("/api/community-alerts", { params: { limit: 1 } }),
        ]);
        if (!active) return;
        setScans(histRes.data?.job_scans || []);
        setVerifiedReportsTotal(repRes.data?.total || 0);
        setAlertsTotal(alertRes.data?.total || 0);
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

  const suspiciousCount = useMemo(
    () => scans.filter((s) => Number(s.risk_score || 0) >= 60).length,
    [scans]
  );

  const weeklyData = useMemo(() => buildWeeklySeries(scans), [scans]);

  const genuineVsSuspiciousData = useMemo(() => {
    const suspicious = scans.filter((s) => Number(s.risk_score || 0) >= 60).length;
    const genuine = scans.length - suspicious;
    return [
      { name: "Low / Moderate", value: genuine, color: "#0d9488" },
      { name: "Suspicious (60+)", value: suspicious, color: "#dc2626" },
    ];
  }, [scans]);

  const riskDistribution = useMemo(() => {
    const counts = { Low: 0, Moderate: 0, High: 0, "Very High": 0 };
    for (const s of scans) {
      const score = Number(s.risk_score || 0);
      if (score >= 80) counts["Very High"] += 1;
      else if (score >= 60) counts.High += 1;
      else if (score >= 30) counts.Moderate += 1;
      else counts.Low += 1;
    }
    return Object.entries(counts).map(([level, count]) => ({
      level,
      count,
      fill: RISK_COLORS[level],
    }));
  }, [scans]);

  return (
    <div>
      <div className="page-header space-between">
        <div>
          <h1>Dashboard Overview</h1>
          <p>Live summary computed from your real scan history and community safety data.</p>
        </div>
        <Link to="/scan-job" className="btn btn-primary">
          + Scan New Job
        </Link>
      </div>

      {error && <div className="alert alert-error mb-2">{error}</div>}

      {/* Summary Cards */}
      <div className="grid-4 mb-2">
        <div className="card stat-card">
          <div>
            <div className="stat-label">Total Scanned</div>
            <div className="stat-value">{loading ? "—" : scans.length}</div>
          </div>
          <div className="stat-icon" style={{ background: "#ccfbf1", color: "#0f766e" }}>
            <SearchCheck size={20} />
          </div>
        </div>

        <div className="card stat-card">
          <div>
            <div className="stat-label">Suspicious Detected</div>
            <div className="stat-value">{loading ? "—" : suspiciousCount}</div>
          </div>
          <div className="stat-icon" style={{ background: "#fee2e2", color: "#dc2626" }}>
            <AlertTriangle size={20} />
          </div>
        </div>

        <div className="card stat-card">
          <div>
            <div className="stat-label">Verified Scam Reports</div>
            <div className="stat-value">{loading ? "—" : verifiedReportsTotal}</div>
          </div>
          <div className="stat-icon" style={{ background: "#ffedd5", color: "#ea580c" }}>
            <FileWarning size={20} />
          </div>
        </div>

        <div className="card stat-card">
          <div>
            <div className="stat-label">Community Alerts</div>
            <div className="stat-value">{loading ? "—" : alertsTotal}</div>
          </div>
          <div className="stat-icon" style={{ background: "#e0f2fe", color: "#0284c7" }}>
            <BellRing size={20} />
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid-2 mb-2">
        <div className="card">
          <h2 className="card-title">Weekly Scan Activity (Last 7 Days)</h2>
          <div style={{ width: "100%", height: 250 }}>
            <ResponsiveContainer>
              <LineChart data={weeklyData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="day" fontSize={12} />
                <YAxis allowDecimals={false} fontSize={12} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="total" name="Total Scans" stroke="#0d9488" strokeWidth={2.5} />
                <Line type="monotone" dataKey="suspicious" name="Suspicious" stroke="#dc2626" strokeWidth={2.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h2 className="card-title">Genuine vs Suspicious</h2>
          <div style={{ width: "100%", height: 250 }}>
            {scans.length === 0 ? (
              <div className="empty-state">
                <p>No scans yet. Scan a job posting to populate this chart.</p>
              </div>
            ) : (
              <ResponsiveContainer>
                <PieChart>
                  <Pie
                    data={genuineVsSuspiciousData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={56}
                    outerRadius={88}
                    paddingAngle={3}
                  >
                    {genuineVsSuspiciousData.map((entry) => (
                      <Cell key={entry.name} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h2 className="card-title">Risk Distribution</h2>
          <div style={{ width: "100%", height: 240 }}>
            <ResponsiveContainer>
              <BarChart data={riskDistribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="level" fontSize={12} />
                <YAxis allowDecimals={false} fontSize={12} />
                <Tooltip />
                <Bar dataKey="count" name="Scans" radius={[6, 6, 0, 0]}>
                  {riskDistribution.map((entry) => (
                    <Cell key={entry.level} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="space-between mb-2">
            <h2 className="card-title" style={{ marginBottom: 0 }}>Recent Scans</h2>
            <Link to="/scan-history" className="muted-sm" style={{ color: "#0d9488", fontWeight: 600 }}>
              View all →
            </Link>
          </div>
          {scans.length === 0 ? (
            <div className="empty-state">
              <p>You haven't scanned any jobs yet.</p>
              <Link to="/scan-job" className="btn btn-primary btn-sm mt-2">
                Scan your first job
              </Link>
            </div>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Role / Company</th>
                    <th>Score</th>
                    <th>Risk</th>
                  </tr>
                </thead>
                <tbody>
                  {scans.slice(0, 5).map((s) => (
                    <tr key={s.id}>
                      <td>
                        <div style={{ fontWeight: 600 }}>{s.job_title || "Untitled role"}</div>
                        <div className="muted-sm">{s.company_name || "Unknown company"}</div>
                      </td>
                      <td><strong>{Math.round(s.risk_score)}</strong>/100</td>
                      <td><RiskBadge score={s.risk_score} level={s.risk_level} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
