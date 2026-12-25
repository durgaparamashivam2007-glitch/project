import React, { useEffect, useState } from "react";
import { formatDateTime } from "../../components/PaperDetailsModal";
import { createAnnouncement, fetchAnnouncements } from "../../services/api";

export default function AnnouncementsPage() {
  const [items, setItems] = useState([]);
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [type, setType] = useState("Update");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    fetchAnnouncements()
      .then((res) => setItems(res))
      .catch((err) => setError(err.message || "Failed to load announcements."));
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      const created = await createAnnouncement({
        title: title.trim(),
        message: message.trim(),
        announcement_type: type,
      });
      setItems((prev) => [created, ...prev]);
      setTitle("");
      setMessage("");
      setType("Update");
      setSuccess("Announcement published and Platform Admins notified.");
    } catch (err) {
      setError(err.message || "Failed to publish announcement.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Platform Updates &amp; Announcements</h1>
          <p>
            Broadcast maintenance windows, feature updates, and critical notices to
            Platform Administrators.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <h2>Create Announcement</h2>
        </div>
        <div className="card-body">
          <form onSubmit={handleSubmit}>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "2fr 1fr",
                gap: 16,
              }}
            >
              <div className="form-group">
                <label>Title</label>
                <input
                  type="text"
                  className="form-control"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  required
                  minLength={3}
                  placeholder="e.g. Scheduled Maintenance Window"
                />
              </div>
              <div className="form-group">
                <label>Type</label>
                <select
                  className="form-control"
                  value={type}
                  onChange={(e) => setType(e.target.value)}
                >
                  <option value="Update">Update</option>
                  <option value="Maintenance">Maintenance</option>
                  <option value="Critical">Critical</option>
                </select>
              </div>
            </div>
            <div className="form-group">
              <label>Message</label>
              <textarea
                className="form-control"
                rows={4}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                required
                minLength={5}
                placeholder="Write the announcement details..."
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? "Publishing..." : "Publish Announcement"}
            </button>
          </form>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2>Published Announcements ({items.length})</h2>
        </div>
        <div className="card-body">
          {items.length === 0 ? (
            <div className="empty-state">
              <p>No announcements published yet.</p>
            </div>
          ) : (
            <div style={{ display: "grid", gap: 12 }}>
              {items.map((a) => (
                <div
                  key={a.id}
                  style={{
                    border: "1px solid #e2e8f0",
                    borderRadius: 8,
                    padding: 14,
                    background: "#f8fafc",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                    <strong>{a.title}</strong>
                    <span className="status-badge">{a.announcement_type}</span>
                  </div>
                  <p style={{ margin: "8px 0", whiteSpace: "pre-wrap" }}>{a.message}</p>
                  <div style={{ fontSize: 12, color: "#64748b" }}>
                    By {a.created_by_name} • {formatDateTime(a.created_at)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
