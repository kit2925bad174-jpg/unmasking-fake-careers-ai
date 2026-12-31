import React, { useEffect, useState } from "react";
import { Cpu } from "lucide-react";
import api, { getApiErrorMessage } from "../../api/client";

export default function ModelPerformancePage() {
  const [statusData, setStatusData] = useState(null);
  const [metricsData, setMetricsData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const statusRes = await api.get("/api/model/status");
        if (!active) return;
        setStatusData(statusRes.data);

        try {
          const metricsRes = await api.get("/api/model/metrics");
          if (active) setMetricsData(metricsRes.data);
        } catch (mErr) {
          if (mErr?.response?.status !== 404 && active) {
            setError(getApiErrorMessage(mErr));
          }
        }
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

  const models = metricsData?.models ? Object.values(metricsData.models) : [];

  return (
    <div>
      <div className="page-header">
        <h1>ML Model Performance</h1>
        <p>Real evaluation metrics loaded from backend/trained_models/model_metrics.json.</p>
      </div>

      {error && <div className="alert alert-error mb-2">{error}</div>}

      <div className="card mb-2">
        <div className="space-between">
          <div className="row-inline">
            <Cpu size={20} color="#0d9488" />
            <div>
              <div style={{ fontWeight: 700 }}>
                Model Status:{" "}
                {loading
                  ? "Checking..."
                  : statusData?.model_ready
                  ? "Ready (LightGBM Loaded)"
                  : "Not Trained Yet"}
              </div>
              <div className="muted-sm">{statusData?.message}</div>
            </div>
          </div>
          <span className={`badge ${statusData?.model_ready ? "badge-low" : "badge-moderate"}`}>
            {statusData?.status || "unknown"}
          </span>
        </div>
      </div>

      {!loading && !metricsData && (
        <div className="card">
          <h2 className="card-title">No Training Metrics Available Yet</h2>
          <p className="muted" style={{ marginBottom: 12 }}>
            No fabricated accuracy numbers are displayed. To generate real evaluation metrics:
          </p>
          <ol style={{ marginLeft: 20, fontSize: 14, color: "#334155", lineHeight: 1.8 }}>
            <li>Download the EMSCAD CSV to <code>dataset/raw/fake_job_postings.csv</code>.</li>
            <li>Install training packages: <code>backend\.venv\Scripts\python.exe -m pip install -r training\requirements.txt</code></li>
            <li>Run: <code>backend\.venv\Scripts\python.exe -m training.train_model</code></li>
          </ol>
        </div>
      )}

      {metricsData && (
        <div className="form-grid">
          <div className="card">
            <h2 className="card-title">Model Comparison (Held-Out Test Set)</h2>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Model</th>
                    <th>Accuracy</th>
                    <th>Precision</th>
                    <th>Recall</th>
                    <th>F1</th>
                    <th>FPR</th>
                    <th>FNR</th>
                    <th>Train (s)</th>
                    <th>Predict (s)</th>
                  </tr>
                </thead>
                <tbody>
                  {models.map((m) => (
                    <tr key={m.model_name}>
                      <td><strong>{m.model_name}</strong></td>
                      <td>{(m.accuracy * 100).toFixed(2)}%</td>
                      <td>{(m.precision * 100).toFixed(2)}%</td>
                      <td>{(m.recall * 100).toFixed(2)}%</td>
                      <td>{(m.f1_score * 100).toFixed(2)}%</td>
                      <td>{(m.fpr * 100).toFixed(2)}%</td>
                      <td>{(m.fnr * 100).toFixed(2)}%</td>
                      <td>{m.train_time_seconds}</td>
                      <td>{m.predict_time_seconds}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {metricsData.dataset && (
            <div className="card">
              <h2 className="card-title">Dataset &amp; Split Summary</h2>
              <div className="grid-3">
                <div><span className="muted-sm">Usable Rows</span><div><strong>{metricsData.dataset.total_usable_rows}</strong></div></div>
                <div><span className="muted-sm">Train / Test Rows</span><div><strong>{metricsData.dataset.train_rows} / {metricsData.dataset.test_rows}</strong></div></div>
                <div><span className="muted-sm">TF-IDF Vocabulary</span><div><strong>{metricsData.dataset.vocabulary_size}</strong></div></div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
