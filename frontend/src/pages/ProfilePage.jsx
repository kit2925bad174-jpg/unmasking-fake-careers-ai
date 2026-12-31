import React, { useEffect, useState } from "react";
import { Send, User } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import api, { getApiErrorMessage } from "../api/client";
import { StatusBadge } from "../components/RiskBadge";

export default function ProfilePage() {
  const { user } = useAuth();
  const [sub, setSub] = useState(null);
  const [chatId, setChatId] = useState("");
  const [username, setUsername] = useState("");
  const [minSeverity, setMinSeverity] = useState("medium");
  const [keywordsInput, setKeywordsInput] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const res = await api.get("/api/telegram/subscription");
        if (!active) return;
        setSub(res.data);
        setMinSeverity(res.data?.min_severity || "medium");
        setKeywordsInput((res.data?.keywords || []).join(", "));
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

  const handleSaveTelegram = async (e) => {
    e.preventDefault();
    setError("");
    setMessage("");
    setSaving(true);
    try {
      const keywords = keywordsInput
        .split(",")
        .map((k) => k.trim())
        .filter(Boolean);
      const res = await api.post("/api/telegram/subscription", {
        chat_id: chatId.trim(),
        username: username.trim() || null,
        min_severity: minSeverity,
        keywords,
      });
      setSub(res.data);
      setChatId("");
      setMessage("Telegram alert subscription saved (chat ID stored only as HMAC hash).");
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleDisableTelegram = async () => {
    setError("");
    setMessage("");
    setSaving(true);
    try {
      await api.delete("/api/telegram/subscription");
      setSub((prev) => ({ ...(prev || {}), is_active: false }));
      setMessage("Telegram alerts paused.");
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <h1>Profile &amp; Settings</h1>
        <p>Manage your student account details and Telegram scam alert preferences.</p>
      </div>

      {error && <div className="alert alert-error mb-2">{error}</div>}
      {message && <div className="alert alert-success mb-2">{message}</div>}

      <div className="grid-2">
        {/* Account Card */}
        <div className="card">
          <div className="row-inline mb-2">
            <User size={18} color="#0d9488" />
            <h2 className="card-title" style={{ marginBottom: 0 }}>Account Information</h2>
          </div>
          <div className="form-grid" style={{ gap: 10 }}>
            <div className="space-between">
              <span className="muted-sm">Full Name</span>
              <strong>{user?.full_name}</strong>
            </div>
            <div className="space-between">
              <span className="muted-sm">Email</span>
              <span>{user?.email}</span>
            </div>
            <div className="space-between">
              <span className="muted-sm">Role</span>
              <span className="badge badge-teal">{user?.role || "user"}</span>
            </div>
            <div className="space-between">
              <span className="muted-sm">Member Since</span>
              <span>{user?.created_at ? new Date(user.created_at).toLocaleDateString() : "—"}</span>
            </div>
          </div>
        </div>

        {/* Telegram Subscription Card */}
        <div className="card">
          <div className="space-between mb-2">
            <div className="row-inline">
              <Send size={18} color="#0d9488" />
              <h2 className="card-title" style={{ marginBottom: 0 }}>Telegram Alert Subscription</h2>
            </div>
            {!loading && (
              <StatusBadge status={sub?.is_active ? "Verified" : "Unverified"} />
            )}
          </div>

          <p className="muted-sm mb-2">
            Status:{" "}
            <strong>{loading ? "Checking..." : sub?.is_active ? "Active" : "Not subscribed"}</strong>
            {sub?.chat_id_hash_preview && ` · Hash: ${sub.chat_id_hash_preview}`}
          </p>

          <form onSubmit={handleSaveTelegram} className="form-grid">
            <div className="field">
              <label htmlFor="chatId">Telegram Chat ID *</label>
              <input
                id="chatId"
                required
                placeholder="e.g. 123456789"
                value={chatId}
                onChange={(e) => setChatId(e.target.value)}
              />
            </div>

            <div className="form-row">
              <div className="field">
                <label htmlFor="username">Telegram Username (optional)</label>
                <input
                  id="username"
                  placeholder="@student_handle"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="minSeverity">Minimum Alert Severity</label>
                <select
                  id="minSeverity"
                  value={minSeverity}
                  onChange={(e) => setMinSeverity(e.target.value)}
                >
                  <option value="low">Low &amp; above</option>
                  <option value="medium">Medium &amp; above</option>
                  <option value="high">High &amp; Critical</option>
                  <option value="critical">Critical only</option>
                </select>
              </div>
            </div>

            <div className="field">
              <label htmlFor="keywords">Watch Keywords (comma-separated)</label>
              <input
                id="keywords"
                placeholder="internship, data entry, registration fee"
                value={keywordsInput}
                onChange={(e) => setKeywordsInput(e.target.value)}
              />
            </div>

            <div className="row-inline">
              <button type="submit" className="btn btn-primary btn-sm" disabled={saving}>
                {saving ? "Saving..." : sub?.is_active ? "Update Subscription" : "Enable Telegram Alerts"}
              </button>
              {sub?.is_active && (
                <button
                  type="button"
                  className="btn btn-danger-outline btn-sm"
                  disabled={saving}
                  onClick={handleDisableTelegram}
                >
                  Pause Alerts
                </button>
              )}
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
