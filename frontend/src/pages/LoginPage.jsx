import React, { useState } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { Shield, ShieldAlert } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { getApiErrorMessage } from "../api/client";

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();

  const isAdminPortal = searchParams.get("portal") === "admin";
  const from = location.state?.from?.pathname;

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const loggedInUser = await login(email, password);
      const role = loggedInUser?.role || loggedInUser?.user?.role;

      if (role === "admin" || isAdminPortal) {
        navigate(from && from.startsWith("/admin") ? from : "/admin", { replace: true });
      } else {
        navigate(from || "/dashboard", { replace: true });
      }
    } catch (err) {
      setError(getApiErrorMessage(err, "Invalid email or password."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-shell">
      <div className="auth-card">
        <div className="auth-header">
          <div
            className="brand-icon"
            style={isAdminPortal ? { background: "rgba(94, 234, 212, 0.15)", color: "#5eead4" } : undefined}
          >
            {isAdminPortal ? <ShieldAlert size={20} /> : <Shield size={20} />}
          </div>
          <h1>{isAdminPortal ? "Admin Portal Sign In" : "Student Sign In"}</h1>
          <p className="muted-sm">
            {isAdminPortal
              ? "Manage scam reports, community alerts, and AI model performance"
              : "Access your Unmasking Fake Careers AI dashboard"}
          </p>
        </div>

        {error && <div className="alert alert-error mb-2">{error}</div>}

        <form onSubmit={handleSubmit} className="form-grid">
          <div className="field">
            <label htmlFor="email">Email Address</label>
            <input
              id="email"
              type="email"
              required
              autoComplete="email"
              placeholder={isAdminPortal ? "admin@fakecareers.com" : "student@university.edu"}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <div className="field">
            <label htmlFor="password">Password</label>
            <input
              id="password"
              type="password"
              required
              autoComplete="current-password"
              placeholder="Enter your password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>

          <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
            {submitting
              ? "Signing in..."
              : isAdminPortal
                ? "Sign In to Admin Portal"
                : "Sign In"}
          </button>
        </form>

        {!isAdminPortal ? (
          <>
            <p className="auth-footer">
              New here? <Link to="/register">Create a student account</Link>
            </p>
            <p className="auth-footer">
              Administrator? <Link to="/login?portal=admin">Go to Admin Sign In</Link>
            </p>
          </>
        ) : (
          <p className="auth-footer">
            Student? <Link to="/login">Switch to Student Sign In</Link>
          </p>
        )}

        <p className="auth-footer">
          <Link to="/">← Back to home</Link>
        </p>
      </div>
    </div>
  );
}