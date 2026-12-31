import React, { useEffect, useMemo, useState } from "react";
import { Search } from "lucide-react";
import api, { getApiErrorMessage } from "../api/client";
import { RiskBadge } from "../components/RiskBadge";

export default function ScanHistoryPage() {
  const [scans, setScans] = useState([]);
  const [search, setSearch] = useState("");
  const [riskFilter, setRiskFilter] = useState("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const res = await api.get("/api/scan-history", {
          params: { scan_type: "jobs", limit: 100 },
        });
        if (active) setScans(res.data?.job_scans || []);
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

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return scans.filter((s) => {
      const matchesRisk =
        riskFilter === "ALL" ||
        (s.risk_level || "").toLowerCase() === riskFilter.toLowerCase();
      if (!matchesRisk) return false;
      if (!q) return true;
      const hay = `${s.job_title || ""} ${s.company_name || ""} ${s.job_url || ""}`.toLowerCase();
      return hay.includes(q);
    });
  }, [scans, search, riskFilter]);

  return (
    <div>
      <div className="page-header">
        <h1>Scan History</h1>
        <p>Search and filter your previous job posting scans by risk level.</p>
      </div>

      {error && <div className="alert alert-error mb-2">{error}</div>}

      <div className="card mb-2">
        <div className="form-row">
          <div className="field">
            <label htmlFor="search">Search by job title, company, or URL</label>
            <div style={{ position: "relative" }}>
              <input
                id="search"
                placeholder="Search scans..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                style={{ paddingLeft: 36 }}
              />
              <Search
                size={16}
                color="#64748b"
                style={{ position: "absolute", left: 11, top: 12 }}
              />
            </div>
          </div>

          <div className="field">
            <label htmlFor="riskFilter">Filter by Risk Level</label>
            <select
              id="riskFilter"
              value={riskFilter}
              onChange={(e) => setRiskFilter(e.target.value)}
            >
              <option value="ALL">All Risk Levels</option>
              <option value="Very High">Very High (80–100)</option>
              <option value="High">High (60–79)</option>
              <option value="Moderate">Moderate (30–59)</option>
              <option value="Low">Low (0–29)</option>
            </select>
          </div>
        </div>
      </div>

      <div className="card">
        {loading ? (
          <p className="muted">Loading scan history...</p>
        ) : filtered.length === 0 ? (
          <div className="empty-state">
            <p>No matching scans found.</p>
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Job Title</th>
                  <th>Company</th>
                  <th>Score</th>
                  <th>Risk Level</th>
                  <th>Top Reason</th>
                  <th>Date</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((s) => (
                  <tr key={s.id}>
                    <td><strong>{s.job_title || "Untitled role"}</strong></td>
                    <td>{s.company_name || "—"}</td>
                    <td>{Math.round(s.risk_score)}/100</td>
                    <td><RiskBadge score={s.risk_score} level={s.risk_level} /></td>
                    <td className="muted-sm">
                      {Array.isArray(s.red_flags) && s.red_flags.length > 0
                        ? s.red_flags[0]
                        : "—"}
                    </td>
                    <td className="muted-sm">
                      {s.created_at ? new Date(s.created_at).toLocaleDateString() : "—"}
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
