import React, { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Bell,
  ClipboardCheck,
  Cpu,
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

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);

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
          <Outlet context={{ setUnreadCount }} />
        </main>
      </div>
    </div>
  );
}
