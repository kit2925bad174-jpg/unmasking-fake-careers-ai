import React from "react";
import { Link } from "react-router-dom";
import {
  FileText,
  Link2,
  MessageSquareWarning,
  SearchCheck,
  Shield,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

const FEATURES = [
  {
    icon: SearchCheck,
    title: "AI Job Posting Scanner",
    desc: "Combine LightGBM fraud detection, heuristics, URL risk, and employer domain checks in one explainable 0–100 score.",
  },
  {
    icon: MessageSquareWarning,
    title: "WhatsApp / SMS Analyzer",
    desc: "Paste suspicious recruiter chats to spot registration fees, OTP/bank requests, urgency tactics, and hidden links.",
  },
  {
    icon: Link2,
    title: "SSRF-Safe URL Checker",
    desc: "Inspect application links for IP literals, URL shorteners, lookalike subdomains, and domain mismatches without blind fetching.",
  },
  {
    icon: FileText,
    title: "PDF Offer Letter Inspector",
    desc: "Upload PDFs (up to 5 MB) to inspect creator/producer metadata, embedded images, and suspicious offer wording.",
  },
  {
    icon: ShieldAlert,
    title: "Verified Community Alerts",
    desc: "Stay ahead of campus and online hiring scams with privacy-preserving HMAC-hashed report matching.",
  },
  {
    icon: ShieldCheck,
    title: "Chrome Extension Ready",
    desc: "Automatically warns you directly on supported job boards and the local demo site before you apply.",
  },
];

export default function LandingPage() {
  const { isAuthenticated, user } = useAuth();
  const isAdmin = user?.role === "admin";
  const dashboardPath = isAdmin ? "/admin" : "/dashboard";

  return (
    <div>
      <nav className="landing-nav">
        <div className="landing-brand">
          <div className="brand-icon">
            <Shield size={20} />
          </div>
          <span>Unmasking Fake Careers AI</span>
        </div>
        <div className="row-inline">
          {isAuthenticated ? (
            <Link to={dashboardPath} className="btn btn-primary btn-sm">
              {isAdmin ? "Open Admin Portal" : "Open Dashboard"}
            </Link>
          ) : (
            <>
              <Link to="/login?portal=admin" className="btn btn-outline btn-sm">
                Admin Portal
              </Link>
              <Link to="/login" className="btn btn-outline btn-sm">
                Log in
              </Link>
              <Link to="/register" className="btn btn-primary btn-sm">
                Create Free Account
              </Link>
            </>
          )}
        </div>
      </nav>

      <section className="hero">
        <div className="hero-inner">
          <div className="hero-pill">
            <ShieldCheck size={15} /> Student Cybersecurity &amp; Career Protection
          </div>
          <h1>Stop Fake Job Offers Before They Cost You Money or Data</h1>
          <p>
            Analyze job descriptions, WhatsApp messages, suspicious URLs, and PDF offer letters
            with explainable risk scores, recruiter checks, and verified community scam alerts.
          </p>
          <div className="hero-actions">
            <Link to={isAuthenticated ? dashboardPath : "/register"} className="btn btn-primary">
              {isAuthenticated
                ? isAdmin
                  ? "Go to Admin Portal"
                  : "Go to My Dashboard"
                : "Get Started Free"}
            </Link>
            <Link to="/login" className="btn btn-outline">
              Student Sign In
            </Link>
            <Link
              to="/login?portal=admin"
              className="btn btn-outline"
              style={{
                borderColor: "#5eead4",
                color: "#5eead4",
              }}
            >
              Admin Sign In
            </Link>
          </div>
        </div>
      </section>

      <section className="landing-section">
        <div className="section-heading">
          <h2>Built to Protect Students &amp; Job Seekers</h2>
          <p className="muted">Privacy-conscious analysis backed by FastAPI and HMAC-SHA-256 deduplication.</p>
        </div>

        <div className="grid-3">
          {FEATURES.map(({ icon: Icon, title, desc }) => (
            <div key={title} className="card">
              <div className="feature-icon">
                <Icon size={22} />
              </div>
              <h3 className="card-title">{title}</h3>
              <p className="muted-sm">{desc}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}