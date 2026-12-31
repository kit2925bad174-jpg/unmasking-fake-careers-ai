import React from "react";
import { AlertCircle, CheckCircle2, ShieldCheck } from "lucide-react";

const TIPS = [
  {
    title: "Never Pay Registration, Training, or Equipment Fees",
    detail:
      "Legitimate employers do not charge candidates for interviews, onboarding kits, security deposits, or ID activation via UPI, wire transfer, or gift cards.",
  },
  {
    title: "Verify Recruiter Email Domains",
    detail:
      "Be cautious if someone claiming to represent a major company writes from @gmail.com, @yahoo.com, or a lookalike domain (e.g., company-careers-hr.xyz).",
  },
  {
    title: "Never Share OTPs, Bank PINs, or Sensitive IDs Early",
    detail:
      "Bank details, tax IDs, and identity documents are only collected through secure HR onboarding portals after a verified offer—never over WhatsApp or Telegram.",
  },
  {
    title: "Watch Out for 'No Interview' & Extreme Urgency",
    detail:
      "Scammers pressure students with 'today only' or 'immediate joining within 2 hours' to stop you from verifying the offer with your campus placement cell or peers.",
  },
  {
    title: "Cross-Check on the Official Careers Page",
    detail:
      "Always search the company's official website independently and confirm the job ID exists before clicking shortened links (bit.ly, tinyurl) or submitting personal data.",
  },
];

export default function SafetyTipsPage() {
  return (
    <div>
      <div className="page-header">
        <h1>Student Job Safety Tips</h1>
        <p>Essential habits to protect yourself from fake internships and recruitment scams.</p>
      </div>

      <div className="form-grid">
        {TIPS.map((tip) => (
          <div key={tip.title} className="card">
            <div className="row-inline" style={{ marginBottom: 6 }}>
              <ShieldCheck size={19} color="#0d9488" />
              <h2 className="card-title" style={{ marginBottom: 0 }}>{tip.title}</h2>
            </div>
            <p className="muted" style={{ fontSize: 14 }}>{tip.detail}</p>
          </div>
        ))}

        <div className="grid-2">
          <div className="card">
            <div className="row-inline mb-2">
              <CheckCircle2 size={18} color="#16a34a" />
              <h3 className="card-title" style={{ marginBottom: 0 }}>Safe Verification Checklist</h3>
            </div>
            <ul className="reason-list">
              <li>Confirm the job listing on the employer’s official domain.</li>
              <li>Expect a structured interview process with verifiable interviewers.</li>
              <li>Ask your university placement office if an unknown recruiter contacts you.</li>
            </ul>
          </div>

          <div className="card">
            <div className="row-inline mb-2">
              <AlertCircle size={18} color="#dc2626" />
              <h3 className="card-title" style={{ marginBottom: 0 }}>If You Already Paid or Shared Info</h3>
            </div>
            <ul className="reason-list">
              <li>Immediately contact your bank to freeze affected cards or report fraudulent UPI/wire transfers.</li>
              <li>Change passwords and enable 2FA on email accounts if credentials were shared.</li>
              <li>Submit a report on the Report a Scam page to warn other students.</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
