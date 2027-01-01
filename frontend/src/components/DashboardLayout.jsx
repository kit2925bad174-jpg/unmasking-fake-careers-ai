import React, { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate, useSearchParams } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Bell,
  ClipboardCheck,
  Cpu,
  ExternalLink,
  FileText,
  Flag,
  History,
  LayoutDashboard,
  Link2,
  LogOut,
  Megaphone,
  Menu,
  MessageSquareWarning,
  SearchCheck,
  Settings,
  Shield,
  ShieldAlert,
  ShieldCheck,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import api from "../api/client";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { to: "/scan-job", label: "Scan a Job", icon: SearchCheck },
  { to: "/message-analyzer", label: "Message Analyzer", icon: MessageSquareWarning },
  { to: "/url-checker", label: "URL Checker", icon: Link2 },
  { to: "/pdf-inspector", label: "PDF Inspector", icon: FileText },
  { to: "/scan-history", label: "Scan History", icon: History },
  { to: "/community-alerts", label: "Community Alerts", icon: ShieldAlert },
  { to: "/report-scam", label: "Report a Scam", icon: Flag },
  { to: "/safety-tips", label: "Safety Tips", icon: ShieldCheck },
  { to: "/notifications", label: "Notifications", icon: Bell, showBadge: true },
  { to: "/profile", label: "Profile & Settings", icon: Settings },
];

const ADMIN_NAV_ITEMS = [
  { to: "/admin", label: "Admin Overview", icon: BarChart3, end: true },
  { to: "/admin/pending-reports", label: "Pending Reports", icon: ClipboardCheck },
  { to: "/admin/alerts", label: "Alerts Management", icon: Megaphone },
  { to: "/admin/model-performance", label: "Model Performance", icon: Cpu },
];

function getRiskTheme(score) {
  if (score >= 80) {
    return {
      border: "#ef4444",
      bg: "rgba(239, 68, 68, 0.12)",
      text: "#fca5a5",
      badgeBg: "#ef4444",
      summary: "Strong scam indicators detected. Avoid sharing money or personal info.",
    };
  }
  if (score >= 60) {
    return {
      border: "#f97316",
      bg: "rgba(249, 115, 22, 0.12)",
      text: "#fdba74",
      badgeBg: "#f97316",
      summary: "Multiple risk signals found. Verify independently before applying.",
    };
  }
  if (score >= 30) {
    return {
      border: "#eab308",
      bg: "rgba(234, 179, 8, 0.12)",
      text: "#fde047",
      badgeBg: "#ca8a04",
      summary: "Some caution signals found. Double-check company and recruiter details.",
    };
  }
  return {
    border: "#10b981",
    bg: "rgba(16, 185, 129, 0.12)",
    text: "#6ee7b7",
    badgeBg: "#059669",
    summary: "No major scam indicators detected in this job posting. Always verify via the official portal.",
  };
}

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);

  // Read job scan details passed from Chrome Extension
  const isFromExtension = searchParams.get("source") === "extension";
  const extJob = isFromExtension
    ? {
      title: searchParams.get("title") || "Untitled Job Posting",
      company: searchParams.get("company") || "Unknown Company",
      url: searchParams.get("url") || "",
      score: Number(searchParams.get("score") || 0),
      level: searchParams.get("level") || "Low",
    }
    : null;

  const dismissExtensionBanner = () => {
    setSearchParams({}, { replace: true });
  };

  useEffect(() => {
    let active = true;
    async function loadUnread() {
      try {
        const res = await api.get("/api/notifications", { params: { unread_only: true } });
        if (active) setUnreadCount(res.data?.unread_count || 0);
      } catch {
        // Silent fail on badge polling
      }
    }
    loadUnread();
    return () => {
      active = false;
    };
  }, []);

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  const theme = extJob ? getRiskTheme(extJob.score) : null;

  return (
    <div className="dashboard-shell">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div className="sidebar-backdrop" onClick={() => setSidebarOpen(false)} />
      )}

      {/* Dark Navy Sidebar */}
      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
        <div className="sidebar-brand">
          <div className="brand-icon">
            <Shield size={20} />
          </div>
          <div>
            <div className="brand-title">Fake Careers AI</div>
            <div className="brand-sub">Student Safety Portal</div>
          </div>
          <button
            type="button"
            className="mobile-close-btn"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close sidebar"
          >
            <X size={20} />
          </button>
        </div>

        <nav className="sidebar-nav">
          {NAV_ITEMS.map(({ to, label, icon: Icon, showBadge }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
              onClick={() => setSidebarOpen(false)}
            >
              <Icon size={18} />
              <span>{label}</span>
              {showBadge && unreadCount > 0 && (
                <span className="nav-badge">{unreadCount}</span>
              )}
            </NavLink>
          ))}

          {user?.role === "admin" && (
            <>
              <div
                style={{
                  margin: "12px 8px 4px",
                  paddingTop: "10px",
                  borderTop: "1px solid rgba(255,255,255,0.08)",
                  fontSize: "10.5px",
                  fontWeight: 700,
                  letterSpacing: "0.08em",
                  textTransform: "uppercase",
                  color: "#5eead4",
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                }}
              >
                <Activity size={13} /> Admin Panel
              </div>
              {ADMIN_NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={Boolean(end)}
                  className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
                  onClick={() => setSidebarOpen(false)}
                >
                  <Icon size={18} />
                  <span>{label}</span>
                </NavLink>
              ))}
            </>
          )}
        </nav>

        <div className="sidebar-footer">
          <div className="user-chip">
            <div className="user-avatar">
              {(user?.full_name || "S").charAt(0).toUpperCase()}
            </div>
            <div className="user-meta">
              <div className="user-name">{user?.full_name || "Student"}</div>
              <div className="user-email">{user?.email}</div>
            </div>
          </div>
          <button type="button" className="logout-btn" onClick={handleLogout}>
            <LogOut size={16} />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="main-area">
        <header className="mobile-topbar">
          <button
            type="button"
            className="icon-btn"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open menu"
          >
            <Menu size={22} />
          </button>
          <span className="mobile-title">Unmasking Fake Careers AI</span>
          <NavLink to="/notifications" className="icon-btn relative" aria-label="Notifications">
            <Bell size={20} />
            {unreadCount > 0 && <span className="dot-badge" />}
          </NavLink>
        </header>

        <main className="page-content">
          {extJob && theme && (
            <div
              style={{
                marginBottom: "20px",
                padding: "16px 20px",
                borderRadius: "12px",
                border: `1px solid ${theme.border}`,
                borderLeft: `5px solid ${theme.border}`,
                background: theme.bg,
                color: "#f8fafc",
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "flex-start",
                  gap: "12px",
                }}
              >
                <div>
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: "10px",
                      flexWrap: "wrap",
                      marginBottom: "6px",
                    }}
                  >
                    <span
                      style={{
                        background: theme.badgeBg,
                        color: "#fff",
                        padding: "3px 10px",
                        borderRadius: "999px",
                        fontSize: "12px",
                        fontWeight: 700,
                      }}
                    >
                      {extJob.level} Risk · {extJob.score}/100
                    </span>
                    <span style={{ fontSize: "12px", color: "#94a3b8", fontWeight: 600 }}>
                      Scanned via Chrome Extension
                    </span>
                  </div>
                  <h3 style={{ margin: "0 0 4px 0", fontSize: "17px", fontWeight: 700 }}>
                    {extJob.title} — {extJob.company}
                  </h3>
                  <p style={{ margin: 0, fontSize: "13.5px", color: theme.text }}>
                    {theme.summary}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={dismissExtensionBanner}
                  aria-label="Close extension scan result"
                  style={{
                    background: "transparent",
                    border: "none",
                    color: "#94a3b8",
                    cursor: "pointer",
                    padding: "4px",
                  }}
                >
                  <X size={18} />
                </button>
              </div>

              <div
                style={{
                  display: "flex",
                  gap: "12px",
                  marginTop: "12px",
                  flexWrap: "wrap",
                }}
              >
                {extJob.url && (
                  <a
                    href={extJob.url}
                    target="_blank"
                    rel="noreferrer"
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: "6px",
                      fontSize: "13px",
                      color: "#5eead4",
                      textDecoration: "none",
                      fontWeight: 600,
                    }}
                  >
                    <ExternalLink size={14} /> View Original Job
                  </a>
                )}
                <NavLink
                  to="/report-scam"
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "6px",
                    fontSize: "13px",
                    color: "#f8fafc",
                    textDecoration: "none",
                    fontWeight: 600,
                  }}
                >
                  <Flag size={14} /> Report This Job
                </NavLink>
              </div>
            </div>
          )}

          <Outlet context={{ setUnreadCount }} />
        </main>
      </div>
    </div>
  );
}