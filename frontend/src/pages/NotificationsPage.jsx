import React, { useCallback, useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { Bell, Check } from "lucide-react";
import api, { getApiErrorMessage } from "../api/client";

export default function NotificationsPage() {
  const outletCtx = useOutletContext() || {};
  const [items, setItems] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/api/notifications", { params: { limit: 50 } });
      const nextItems = res.data?.items || [];
      const nextUnread = res.data?.unread_count || 0;
      setItems(nextItems);
      setUnreadCount(nextUnread);
      if (outletCtx.setUnreadCount) outletCtx.setUnreadCount(nextUnread);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [outletCtx]);

  useEffect(() => {
    loadNotifications();
  }, [loadNotifications]);

  const markAsRead = async (id) => {
    try {
      await api.patch(`/api/notifications/${id}/read`);
      setItems((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
      );
      setUnreadCount((prev) => {
        const next = Math.max(0, prev - 1);
        if (outletCtx.setUnreadCount) outletCtx.setUnreadCount(next);
        return next;
      });
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  return (
    <div>
      <div className="page-header space-between">
        <div>
          <h1>Notifications</h1>
          <p>In-app security advisories and updates on your submitted scam reports.</p>
        </div>
        <span className="badge badge-teal">{unreadCount} Unread</span>
      </div>

      {error && <div className="alert alert-error mb-2">{error}</div>}

      <div className="card">
        {loading ? (
          <p className="muted">Loading notifications...</p>
        ) : items.length === 0 ? (
          <div className="empty-state">
            <Bell size={28} color="#94a3b8" style={{ marginBottom: 8 }} />
            <p>You have no notifications yet.</p>
          </div>
        ) : (
          <div className="form-grid">
            {items.map((n) => (
              <div
                key={n.id}
                style={{
                  padding: "14px 16px",
                  borderRadius: 10,
                  border: "1px solid #e2e8f0",
                  background: n.is_read ? "#ffffff" : "#f0fdfa",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "flex-start",
                  gap: 12,
                }}
              >
                <div>
                  <div className="row-inline" style={{ marginBottom: 4 }}>
                    <strong>{n.title}</strong>
                    {!n.is_read && <span className="badge badge-teal">New</span>}
                  </div>
                  <p style={{ fontSize: 13.5, color: "#334155", marginBottom: 4 }}>{n.message}</p>
                  <span className="muted-sm">
                    {new Date(n.created_at).toLocaleString()} · {n.notification_type}
                  </span>
                </div>
                {!n.is_read && (
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    onClick={() => markAsRead(n.id)}
                  >
                    <Check size={14} /> Mark read
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
