import React, { useEffect, useState } from "react";
import { formatDateTime } from "../../components/PaperDetailsModal";
import { fetchIssues, reportIssue } from "../../services/api";

export default function ReportIssuePage() {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("Bug");
  const [priority, setPriority] = useState("Medium");
  const [screenshot, setScreenshot] = useState(null);
  const [issues, setIssues] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function loadIssues() {
    try {
      const list = await fetchIssues();
      setIssues(list);
    } catch (err) {
      setError(err.message || "Failed to load reported issues.");
    }
  }

  useEffect(() => {
    loadIssues();
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("title", title.trim());
      fd.append("description", description.trim());
      fd.append("category", category);
      fd.append("priority", priority);
      if (screenshot) {
        fd.append("screenshot", screenshot);
      }
      const created = await reportIssue(fd);
      setIssues((prev) => [created, ...prev]);
      setTitle("");
      setDescription("");
      setCategory("Bug");
      setPriority("Medium");
      setScreenshot(null);
      setSuccess(`Issue #${created.id} reported to System Administrator.`);
    } catch (err) {
      setError(err.message || "Failed to report issue.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Report an Issue</h1>
          <p>
            Submit technical issues directly to the System Administrator and track
            their resolution status and responses.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <h2>New Issue Report</h2>
        </div>
        <div className="card-body">
          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label>Issue Title</label>
              <input
                type="text"
                className="form-control"
                required
                minLength={3}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Brief summary of the issue"
              />
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
              <div className="form-group">
                <label>Category</label>
                <select
                  className="form-control"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                >
                  <option value="Bug">Bug</option>
                  <option value="Performance">Performance</option>
                  <option value="OCR / Extraction">OCR / Extraction</option>
                  <option value="Security">Security</option>
                  <option value="Other">Other</option>
                </select>
              </div>
              <div className="form-group">
                <label>Priority</label>
                <select
                  className="form-control"
                  value={priority}
                  onChange={(e) => setPriority(e.target.value)}
                >
                  <option value="Low">Low</option>
                  <option value="Medium">Medium</option>
                  <option value="High">High</option>
                  <option value="Critical">Critical</option>
                </select>
              </div>
            </div>
            <div className="form-group">
              <label>Detailed Description</label>
              <textarea
                className="form-control"
                rows={4}
                required
                minLength={5}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Steps to reproduce and expected behavior..."
              />
            </div>
            <div className="form-group">
              <label>Screenshot Attachment (optional, PNG/JPG)</label>
              <input
                type="file"
                className="form-control"
                accept="image/png,image/jpeg"
                onChange={(e) => setScreenshot(e.target.files?.[0] || null)}
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "Submitting..." : "Submit Issue Report"}
            </button>
          </form>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2>My Reported Issues ({issues.length})</h2>
        </div>
        <div className="card-body">
          {issues.length === 0 ? (
            <div className="empty-state">
              <p>You have not reported any issues yet.</p>
            </div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Title</th>
                    <th>Priority</th>
                    <th>Status</th>
                    <th>Admin Response</th>
                    <th>Reported</th>
                  </tr>
                </thead>
                <tbody>
                  {issues.map((i) => (
                    <tr key={i.id}>
                      <td>#{i.id}</td>
                      <td>
                        <strong>{i.title}</strong>
                        <div style={{ fontSize: 12, color: "#64748b" }}>{i.category}</div>
                      </td>
                      <td>
                        <span className="status-badge">{i.priority}</span>
                      </td>
                      <td>
                        <span className="status-badge">{i.status}</span>
                      </td>
                      <td>{i.admin_response || "Awaiting response"}</td>
                      <td>{formatDateTime(i.created_at)}</td>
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
