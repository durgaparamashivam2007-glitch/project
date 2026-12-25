import React, { useEffect, useState } from "react";
import { formatDateTime } from "../../components/PaperDetailsModal";
import {
  fetchHealthStatus,
  fetchSysAdminErrors,
  fetchSysAdminSettings,
  updateSysAdminSettings,
} from "../../services/api";

export default function SystemMonitoringPage() {
  const [health, setHealth] = useState(null);
  const [errors, setErrors] = useState([]);
  const [maxUploadMb, setMaxUploadMb] = useState(50);
  const [settingsMeta, setSettingsMeta] = useState(null);
  const [savingSettings, setSavingSettings] = useState(false);
  const [settingsMsg, setSettingsMsg] = useState("");
  const [errMsg, setErrMsg] = useState("");
  const [loading, setLoading] = useState(true);

  async function refresh() {
    setLoading(true);
    setErrMsg("");
    try {
      const [h, logs, cfg] = await Promise.all([
        fetchHealthStatus(),
        fetchSysAdminErrors(),
        fetchSysAdminSettings(),
      ]);
      setHealth(h);
      setErrors(logs);
      setSettingsMeta(cfg);
      if (cfg && cfg.syllabus_max_upload_mb) {
        setMaxUploadMb(cfg.syllabus_max_upload_mb);
      }
    } catch (err) {
      setErrMsg(err.message || "Failed to load system monitoring data.");
    } finally {
      setLoading(false);
    }
  }

  async function handleSaveUploadLimit(e) {
    e.preventDefault();
    setSettingsMsg("");
    setErrMsg("");
    setSavingSettings(true);
    try {
      const updated = await updateSysAdminSettings({
        syllabus_max_upload_mb: Number(maxUploadMb),
      });
      setSettingsMeta(updated);
      setMaxUploadMb(updated.syllabus_max_upload_mb);
      setSettingsMsg(
        `Maximum syllabus upload size updated to ${updated.syllabus_max_upload_mb} MB. Applies immediately.`
      );
    } catch (err) {
      setErrMsg(err.message || "Failed to update upload limit.");
    } finally {
      setSavingSettings(false);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>System Monitoring &amp; Error Logs</h1>
          <p>Live API health status, database connectivity, and backend exception logs.</p>
        </div>
        <button type="button" className="btn btn-secondary" onClick={refresh}>
          Refresh
        </button>
      </div>

      {errMsg && <div className="alert alert-error">{errMsg}</div>}

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <h2>API &amp; Database Availability</h2>
        </div>
        <div className="card-body">
          {loading || !health ? (
            <div>Checking system availability...</div>
          ) : (
            <div className="detail-grid">
              <div>
                <div className="detail-item-label">Service</div>
                <div className="detail-item-value">{health.service}</div>
              </div>
              <div>
                <div className="detail-item-label">API Health</div>
                <div className="detail-item-value">{health.status}</div>
              </div>
              <div>
                <div className="detail-item-label">Database Dialect</div>
                <div className="detail-item-value">{health.database?.dialect}</div>
              </div>
              <div>
                <div className="detail-item-label">Database Status</div>
                <div className="detail-item-value">
                  {health.database?.connected ? "Connected" : "Disconnected"} (
                  {health.database?.detail})
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <h2>Syllabus Upload Configuration</h2>
        </div>
        <div className="card-body">
          {settingsMsg && <div className="alert alert-success">{settingsMsg}</div>}
          <form
            onSubmit={handleSaveUploadLimit}
            style={{ display: "flex", alignItems: "flex-end", gap: 12, flexWrap: "wrap" }}
          >
            <div className="form-group" style={{ marginBottom: 0, minWidth: 240 }}>
              <label htmlFor="syl-max-mb">
                Maximum Syllabus Upload Size (MB)
              </label>
              <input
                id="syl-max-mb"
                type="number"
                min={settingsMeta?.min_allowed_mb || 1}
                max={settingsMeta?.max_allowed_mb || 500}
                className="form-control"
                value={maxUploadMb}
                onChange={(e) => setMaxUploadMb(e.target.value)}
                required
              />
            </div>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={savingSettings}
            >
              {savingSettings ? "Saving..." : "Save Upload Limit"}
            </button>
          </form>
          <p style={{ fontSize: 12.5, color: "#64748b", marginTop: 10, marginBottom: 0 }}>
            Default: {settingsMeta?.default_syllabus_max_upload_mb || 50} MB • Allowed
            configuration range: {settingsMeta?.min_allowed_mb || 1}–
            {settingsMeta?.max_allowed_mb || 500} MB • Applies immediately to Teacher
            Syllabus Management uploads (PDF, DOCX, JPG, PNG).
          </p>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2>Backend Error Log ({errors.length})</h2>
        </div>
        <div className="card-body">
          {errors.length === 0 ? (
            <div className="empty-state">
              <p>No backend errors recorded.</p>
            </div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Timestamp</th>
                    <th>Method</th>
                    <th>Path</th>
                    <th>Status</th>
                    <th>Error Type</th>
                    <th>Message</th>
                  </tr>
                </thead>
                <tbody>
                  {errors.map((e) => (
                    <tr key={e.id}>
                      <td>#{e.id}</td>
                      <td>{formatDateTime(e.created_at)}</td>
                      <td>{e.method}</td>
                      <td>{e.path}</td>
                      <td>{e.status_code}</td>
                      <td>{e.error_type}</td>
                      <td>
                        <div>{e.message}</div>
                        {e.traceback_text && (
                          <details style={{ marginTop: 4 }}>
                            <summary style={{ cursor: "pointer", fontSize: 12 }}>
                              Traceback
                            </summary>
                            <pre
                              style={{
                                fontSize: 11,
                                whiteSpace: "pre-wrap",
                                background: "#f1f5f9",
                                padding: 8,
                                borderRadius: 6,
                                maxWidth: 420,
                                overflowX: "auto",
                              }}
                            >
                              {e.traceback_text}
                            </pre>
                          </details>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
