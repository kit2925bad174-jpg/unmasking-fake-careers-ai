import React from "react";

export function getRiskMeta(score, level) {
  const normalized = (level || "").toLowerCase();
  if (normalized === "very high" || (score !== undefined && score !== null && Number(score) >= 80)) {
    return { label: "Very High", className: "badge badge-very-high", color: "#dc2626" };
  }
  if (normalized === "high" || (score !== undefined && score !== null && Number(score) >= 60)) {
    return { label: "High", className: "badge badge-high", color: "#ea580c" };
  }
  if (
    normalized === "moderate" ||
    normalized === "medium" ||
    (score !== undefined && score !== null && Number(score) >= 30)
  ) {
    return { label: "Moderate", className: "badge badge-moderate", color: "#ca8a04" };
  }
  return { label: "Low", className: "badge badge-low", color: "#16a34a" };
}

export function RiskBadge({ score, level }) {
  const meta = getRiskMeta(score, level);
  return <span className={meta.className}>{level || meta.label}</span>;
}

export function StatusBadge({ status }) {
  const val = (status || "Unverified").toLowerCase();
  let cls = "badge badge-neutral";
  if (val === "verified") cls = "badge badge-low";
  else if (val === "partially verified") cls = "badge badge-teal";
  else if (val === "suspicious" || val === "rejected" || val === "critical") cls = "badge badge-very-high";
  else if (val === "pending" || val === "medium" || val === "unverified") cls = "badge badge-moderate";
  else if (val === "high") cls = "badge badge-high";
  else if (val === "low") cls = "badge badge-low";

  return <span className={cls}>{status}</span>;
}

export function ScoreGauge({ score, level, subtitle }) {
  const num = Math.max(0, Math.min(100, Math.round(Number(score || 0))));
  const meta = getRiskMeta(num, level);

  return (
    <div className="score-banner" style={{ borderLeftColor: meta.color }}>
      <div className="score-circle" style={{ borderColor: meta.color, color: meta.color }}>
        <span className="score-value">{num}</span>
        <span className="score-denom">/100</span>
      </div>
      <div className="score-details">
        <div className="row-inline">
          <RiskBadge score={num} level={level || meta.label} />
          <span className="muted-sm">Explainable Risk Score</span>
        </div>
        {subtitle && <p className="score-subtitle">{subtitle}</p>}
      </div>
    </div>
  );
}
