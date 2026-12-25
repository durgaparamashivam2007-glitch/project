import React, { useEffect, useState } from "react";
import { formatDateTime } from "../../components/PaperDetailsModal";
import {
  fetchIssues,
  fetchIssueScreenshotBlobUrl,
  updateIssue,
} from "../../services/api";

export default function IssueManagementPage() {
  const [issues, setIssues] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [selected, setSelected] = useState(null);
  const [editStatus, setEditStatus] = useState("New");
  const [editPriority, setEditPriority] = useState("Medium");
  const [editResponse, setEditResponse] = useState("");
  const [saving, setSaving] = useState(false);
  const [screenshotUrl, setScreenshotUrl] = useState("");

  async function loadIssues() {
    setLoading(true);
    try {
      const list = await fetchIssues();
      setIssues(list);
    } catch (err) {
      setError(err.message || "Failed to load reported issues.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadIssues();
  }, []);

  useEffect(() => {
    return () => {
      if (screenshotUrl) URL.revokeObjectURL(screenshotUrl);
    };
  }, [screenshotUrl]);

  async function openIssue(issue) {
    setSelected(issue);
    setEditStatus(issue.status);
    setEditPriority(issue.priority);
    setEditResponse(issue.admin_response || "");
    setError("");
    setSuccess("");
    if (screenshotUrl) {
      URL.revokeObjectURL(screenshotUrl);
      setScreenshotUrl("");
    }
    if (issue.has_screenshot) {
      try {
        const url = await fetchIssueScreenshotBlobUrl(issue.id);
        setScreenshotUrl(url);
      } catch {
        setScreenshotUrl("");
      }
    }
  }

  async function handleUpdate(e) {
    e.preventDefault();
    if (!selected) return;
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const updated = await updateIssue(selected.id, {
        status: editStatus,
        priority: editPriority,
        admin_response: editResponse,
      });
      setSelected(updated);
      setIssues((prev) => prev.map((i) => (i.id === updated.id ? updated : i)));
      setSuccess(`Issue #${updated.id} updated to '${updated.status}'. Reporter notified.`);
    } catch (err) {
      setError(err.message || "Failed to update issue.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Issue Management</h1>
          <p>
            Review issues reported by Platform Admins, inspect screenshots, update
            priority/status, and send resolution notifications.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div
        style={{
          display: "grid",
          gridTemplateColumns: selected ? "1.1fr 1fr" : "1fr",
          gap: 20,
          alignItems: "start",
        }}
      >
        <div className="card">
          <div className="card-header">
            <h2>Reported Issues ({issues.length})</h2>
          </div>
          <div className="card-body">
            {loading ? (
              <div>Loading issues...</div>
            ) : issues.length === 0 ? (
              <div className="empty-state">
                <p>No issues have been reported yet.</p>
              </div>
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Title</th>
                      <th>Category</th>
                      <th>Priority</th>
                      <th>Status</th>
                      <th>Reported</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {issues.map((issue) => (
                      <tr key={issue.id}>
                        <td>#{issue.id}</td>
                        <td>
                          <strong>{issue.title}</strong>
                          <div style={{ fontSize: 12, color: "#64748b" }}>
                            by {issue.reported_by_name}
                          </div>
                        </td>
                        <td>{issue.category}</td>
                        <td>
                          <span className="status-badge">{issue.priority}</span>
                        </td>
                        <td>
                          <span className="status-badge">{issue.status}</span>
                        </td>
                        <td>{formatDateTime(issue.created_at)}</td>
                        <td>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() => openIssue(issue)}
                          >
                            Inspect
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        {selected && (
          <div className="card">
            <div
              className="card-header"
              style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
            >
              <h2>Issue #{selected.id}</h2>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setSelected(null)}
              >
                Close
              </button>
            </div>
            <div className="card-body">
              <h3 style={{ marginTop: 0 }}>{selected.title}</h3>
              <p style={{ whiteSpace: "pre-wrap", color: "#334155" }}>
                {selected.description}
              </p>
              <div style={{ fontSize: 12, color: "#64748b", marginBottom: 12 }}>
                Reported by {selected.reported_by_name} ({selected.reported_by_email}) on{" "}
                {formatDateTime(selected.created_at)}
              </div>

              {selected.has_screenshot && (
                <div style={{ marginBottom: 16 }}>
                  <div className="detail-item-label">Attached Screenshot</div>
                  {screenshotUrl ? (
                    <img
                      src={screenshotUrl}
                      alt={selected.screenshot_filename || "Issue screenshot"}
                      style={{
                        maxWidth: "100%",
                        borderRadius: 8,
                        border: "1px solid #cbd5e1",
                        marginTop: 6,
                      }}
                    />
                  ) : (
                    <div style={{ fontSize: 12 }}>Loading screenshot...</div>
                  )}
                </div>
              )}

              <form onSubmit={handleUpdate}>
                <div className="form-group">
                  <label>Status</label>
                  <select
                    className="form-control"
                    value={editStatus}
                    onChange={(e) => setEditStatus(e.target.value)}
                  >
                    <option value="New">New</option>
                    <option value="In Progress">In Progress</option>
                    <option value="Resolved">Resolved</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Priority</label>
                  <select
                    className="form-control"
                    value={editPriority}
                    onChange={(e) => setEditPriority(e.target.value)}
                  >
                    <option value="Low">Low</option>
                    <option value="Medium">Medium</option>
                    <option value="High">High</option>
                    <option value="Critical">Critical</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Admin Response / Resolution Note</label>
                  <textarea
                    className="form-control"
                    rows={4}
                    placeholder="Explain the fix or next action..."
                    value={editResponse}
                    onChange={(e) => setEditResponse(e.target.value)}
                  />
                </div>
                <button type="submit" className="btn btn-primary" disabled={saving}>
                  {saving ? "Saving..." : "Save & Notify Reporter"}
                </button>
              </form>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
