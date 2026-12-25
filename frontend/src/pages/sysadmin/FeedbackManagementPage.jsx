import React, { useEffect, useState } from "react";
import { formatDateTime } from "../../components/PaperDetailsModal";
import { fetchFeedback, replyFeedback } from "../../services/api";

export default function FeedbackManagementPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [active, setActive] = useState(null);
  const [statusVal, setStatusVal] = useState("Reviewed");
  const [replyText, setReplyText] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    fetchFeedback()
      .then((res) => setItems(res))
      .catch((err) => setError(err.message || "Failed to load feedback."))
      .finally(() => setLoading(false));
  }, []);

  function openItem(fb) {
    setActive(fb);
    setStatusVal(fb.status);
    setReplyText(fb.admin_reply || "");
    setError("");
    setSuccess("");
  }

  async function handleSave(e) {
    e.preventDefault();
    if (!active) return;
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const updated = await replyFeedback(active.id, {
        status: statusVal,
        admin_reply: replyText,
      });
      setItems((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setActive(updated);
      setSuccess(`Reply saved for feedback #${updated.id}.`);
    } catch (err) {
      setError(err.message || "Failed to save feedback reply.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Feedback Management</h1>
          <p>Review feedback and improvement suggestions from Platform Admins.</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div
        style={{
          display: "grid",
          gridTemplateColumns: active ? "1.1fr 1fr" : "1fr",
          gap: 20,
          alignItems: "start",
        }}
      >
        <div className="card">
          <div className="card-header">
            <h2>Feedback History ({items.length})</h2>
          </div>
          <div className="card-body">
            {loading ? (
              <div>Loading feedback...</div>
            ) : items.length === 0 ? (
              <div className="empty-state">
                <p>No feedback submitted yet.</p>
              </div>
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Subject</th>
                      <th>Category</th>
                      <th>Status</th>
                      <th>Submitted</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {items.map((fb) => (
                      <tr key={fb.id}>
                        <td>#{fb.id}</td>
                        <td>
                          <strong>{fb.subject}</strong>
                          <div style={{ fontSize: 12, color: "#64748b" }}>
                            by {fb.submitted_by_name}
                          </div>
                        </td>
                        <td>{fb.category}</td>
                        <td>
                          <span className="status-badge">{fb.status}</span>
                        </td>
                        <td>{formatDateTime(fb.created_at)}</td>
                        <td>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() => openItem(fb)}
                          >
                            Reply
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

        {active && (
          <div className="card">
            <div
              className="card-header"
              style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
            >
              <h2>Respond to #{active.id}</h2>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setActive(null)}
              >
                Close
              </button>
            </div>
            <div className="card-body">
              <h3 style={{ marginTop: 0 }}>{active.subject}</h3>
              <p style={{ whiteSpace: "pre-wrap" }}>{active.message}</p>
              <form onSubmit={handleSave}>
                <div className="form-group">
                  <label>Status</label>
                  <select
                    className="form-control"
                    value={statusVal}
                    onChange={(e) => setStatusVal(e.target.value)}
                  >
                    <option value="Pending">Pending</option>
                    <option value="Reviewed">Reviewed</option>
                    <option value="Planned">Planned</option>
                    <option value="Closed">Closed</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Reply</label>
                  <textarea
                    className="form-control"
                    rows={4}
                    value={replyText}
                    onChange={(e) => setReplyText(e.target.value)}
                    placeholder="Write your reply..."
                  />
                </div>
                <button type="submit" className="btn btn-primary" disabled={saving}>
                  {saving ? "Sending..." : "Save Reply & Notify"}
                </button>
              </form>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
