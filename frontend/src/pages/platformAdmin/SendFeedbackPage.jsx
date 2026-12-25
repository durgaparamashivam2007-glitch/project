import React, { useEffect, useState } from "react";
import { formatDateTime } from "../../components/PaperDetailsModal";
import { fetchFeedback, submitFeedback } from "../../services/api";

export default function SendFeedbackPage() {
  const [subject, setSubject] = useState("");
  const [category, setCategory] = useState("Suggestion");
  const [message, setMessage] = useState("");
  const [items, setItems] = useState([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    fetchFeedback()
      .then((res) => setItems(res))
      .catch((err) => setError(err.message || "Failed to load feedback history."));
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      const created = await submitFeedback({
        subject: subject.trim(),
        category,
        message: message.trim(),
      });
      setItems((prev) => [created, ...prev]);
      setSubject("");
      setMessage("");
      setCategory("Suggestion");
      setSuccess("Feedback sent to System Administrator.");
    } catch (err) {
      setError(err.message || "Failed to send feedback.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Send Feedback</h1>
          <p>Share suggestions and improvement ideas with the System Administrator.</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <h2>New Feedback</h2>
        </div>
        <div className="card-body">
          <form onSubmit={handleSubmit}>
            <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 16 }}>
              <div className="form-group">
                <label>Subject</label>
                <input
                  type="text"
                  className="form-control"
                  required
                  minLength={3}
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                />
              </div>
              <div className="form-group">
                <label>Category</label>
                <select
                  className="form-control"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                >
                  <option value="Suggestion">Suggestion</option>
                  <option value="Feature Request">Feature Request</option>
                  <option value="Usability">Usability</option>
                  <option value="General">General</option>
                </select>
              </div>
            </div>
            <div className="form-group">
              <label>Message</label>
              <textarea
                className="form-control"
                rows={4}
                required
                minLength={5}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? "Sending..." : "Send Feedback"}
            </button>
          </form>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2>Feedback History ({items.length})</h2>
        </div>
        <div className="card-body">
          {items.length === 0 ? (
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
                    <th>Status</th>
                    <th>Admin Reply</th>
                    <th>Submitted</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((fb) => (
                    <tr key={fb.id}>
                      <td>#{fb.id}</td>
                      <td>{fb.subject}</td>
                      <td>
                        <span className="status-badge">{fb.status}</span>
                      </td>
                      <td>{fb.admin_reply || "Pending reply"}</td>
                      <td>{formatDateTime(fb.created_at)}</td>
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
