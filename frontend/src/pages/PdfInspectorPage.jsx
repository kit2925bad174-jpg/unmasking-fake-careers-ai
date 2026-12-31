import React, { useState } from "react";
import { FileText, UploadCloud } from "lucide-react";
import api, { getApiErrorMessage } from "../api/client";
import { ScoreGauge } from "../components/RiskBadge";

const MAX_BYTES = 5 * 1024 * 1024;

export default function PdfInspectorPage() {
  const [file, setFile] = useState(null);
  const [companyName, setCompanyName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  const handleFileChange = (e) => {
    setError("");
    const picked = e.target.files?.[0];
    if (!picked) {
      setFile(null);
      return;
    }
    if (picked.size > MAX_BYTES) {
      setError("File exceeds the 5 MB maximum upload limit.");
      setFile(null);
      return;
    }
    setFile(picked);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) {
      setError("Please select a PDF offer letter first.");
      return;
    }
    setError("");
    setLoading(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      if (companyName.trim()) {
        formData.append("company_name", companyName.trim());
      }
      const res = await api.post("/api/analyze-document", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setResult(res.data);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const doc = result?.document_inspection;
  const risk = result?.combined_risk;

  return (
    <div>
      <div className="page-header">
        <h1>PDF Offer Letter Inspector</h1>
        <p>
          Upload an offer letter PDF (max 5 MB) to inspect document metadata, embedded images, and
          fraud wording in the extracted text.
        </p>
      </div>

      {error && <div className="alert alert-error mb-2">{error}</div>}

      <div className="card mb-2">
        <form onSubmit={handleSubmit} className="form-grid">
          <label className="dropzone">
            <input
              type="file"
              accept="application/pdf,.pdf"
              style={{ display: "none" }}
              onChange={handleFileChange}
            />
            <UploadCloud size={28} color="#0d9488" style={{ marginBottom: 8 }} />
            <div style={{ fontWeight: 600 }}>
              {file ? `${file.name} (${(file.size / 1024).toFixed(1)} KB)` : "Click to select a PDF offer letter"}
            </div>
            <div className="muted-sm mt-1">PDF only · Maximum 5 MB · Processed in memory</div>
          </label>

          <div className="field">
            <label htmlFor="companyName">Claimed Company Name (optional)</label>
            <input
              id="companyName"
              placeholder="e.g. Acme Corp"
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
            />
          </div>

          <div>
            <button type="submit" className="btn btn-primary" disabled={loading || !file}>
              <FileText size={18} />
              {loading ? "Inspecting PDF..." : "Inspect Offer Letter"}
            </button>
          </div>
        </form>
      </div>

      {result && doc && (
        <div className="form-grid">
          {risk && (
            <ScoreGauge
              score={risk.risk_score}
              level={risk.risk_level}
              subtitle={`Extracted text risk combined with document checks (${doc.page_count} page(s), ${doc.embedded_image_count} image(s)).`}
            />
          )}

          <div className="alert alert-warning">{doc.disclaimer}</div>

          <div className="grid-2">
            <div className="card">
              <h2 className="card-title">PDF Metadata (PyMuPDF &amp; pikepdf)</h2>
              <div className="form-grid" style={{ gap: 8 }}>
                <div className="space-between"><span className="muted-sm">Page Count</span><strong>{doc.page_count}</strong></div>
                <div className="space-between"><span className="muted-sm">PDF Version</span><span>{doc.pdf_version || "—"}</span></div>
                <div className="space-between"><span className="muted-sm">Author</span><span>{doc.metadata?.author || "—"}</span></div>
                <div className="space-between"><span className="muted-sm">Creator</span><span>{doc.metadata?.creator || "—"}</span></div>
                <div className="space-between"><span className="muted-sm">Producer</span><span>{doc.metadata?.producer || "—"}</span></div>
                <div className="space-between"><span className="muted-sm">Created</span><span>{doc.metadata?.creation_date || "—"}</span></div>
                <div className="space-between"><span className="muted-sm">Modified</span><span>{doc.metadata?.modification_date || "—"}</span></div>
                <div className="space-between"><span className="muted-sm">Embedded Images</span><span>{doc.embedded_image_count}</span></div>
              </div>
            </div>

            <div className="card">
              <h2 className="card-title">Metadata &amp; Text Indicators</h2>
              <ul className="reason-list">
                {(doc.indicators || []).map((ind, idx) => (
                  <li key={`ind-${idx}`}>{ind.detail}</li>
                ))}
                {(risk?.reasons || []).map((r, idx) => (
                  <li key={`risk-${idx}`}>{r}</li>
                ))}
              </ul>
            </div>
          </div>

          {doc.embedded_images?.length > 0 && (
            <div className="card">
              <h2 className="card-title">Embedded Image Metadata</h2>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Page</th>
                      <th>Format</th>
                      <th>Dimensions</th>
                      <th>Metadata</th>
                    </tr>
                  </thead>
                  <tbody>
                    {doc.embedded_images.map((img, idx) => (
                      <tr key={idx}>
                        <td>{img.page}</td>
                        <td>{img.image_format || img.ext || "—"}</td>
                        <td>{img.width} × {img.height}</td>
                        <td>{img.metadata ? JSON.stringify(img.metadata) : "None"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
