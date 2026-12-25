import React, { useEffect, useState } from "react";
import { formatDateTime } from "../../components/PaperDetailsModal";
import {
  fetchAnnouncements,
  fetchNotifications,
  markNotificationRead,
} from "../../services/api";

export default function SystemUpdatesPage() {
  const [announcements, setAnnouncements] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  async function loadData() {
    setLoading(true);
    try {
      const [anns, notifs] = await Promise.all([
        fetchAnnouncements(),
        fetchNotifications(),
      ]);
      setAnnouncements(anns);
      setNotifications(notifs);
    } catch (err) {
      setError(err.message || "Failed to load system updates.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  async function handleRead(id) {
    try {
      await markNotificationRead(id);
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
      );
    } catch {
      // ignore
    }
  }

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>System Updates &amp; Notifications</h1>
          <p>
            Track announcements, maintenance alerts, and issue/feedback updates from
            the System Administrator.
          </p>
        </div>
        <button type="button" className="btn btn-secondary" onClick={loadData}>
          Refresh
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <h2>Notifications ({unreadCount} unread)</h2>
        </div>
        <div className="card-body">
          {loading ? (
            <div>Loading notifications...</div>
          ) : notifications.length === 0 ? (
            <div className="empty-state">
              <p>No notifications yet.</p>
            </div>
          ) : (
            <div style={{ display: "grid", gap: 10 }}>
              {notifications.map((n) => (
                <div
                  key={n.id}
                  style={{
                    border: `1px solid ${n.is_read ? "#e2e8f0" : "#93c5fd"}`,
                    background: n.is_read ? "#ffffff" : "#eff6ff",
                    borderRadius: 8,
                    padding: 12,
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: 12,
                  }}
                >
                  <div>
                    <div style={{ fontWeight: 600 }}>
                      {n.title}{" "}
                      {!n.is_read && (
                        <span className="status-badge" style={{ marginLeft: 6 }}>
                          New
                        </span>
                      )}
                    </div>
                    <div style={{ fontSize: 13, color: "#334155", marginTop: 4 }}>
                      {n.message}
                    </div>
                    <div style={{ fontSize: 12, color: "#64748b", marginTop: 4 }}>
                      {n.notification_type} • {formatDateTime(n.created_at)}
                    </div>
                  </div>
                  {!n.is_read && (
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => handleRead(n.id)}
                    >
                      Mark Read
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2>Platform Announcements ({announcements.length})</h2>
        </div>
        <div className="card-body">
          {announcements.length === 0 ? (
            <div className="empty-state">
              <p>No announcements posted yet.</p>
            </div>
          ) : (
            <div style={{ display: "grid", gap: 12 }}>
              {announcements.map((a) => (
                <div
                  key={a.id}
                  style={{
                    border: "1px solid #e2e8f0",
                    borderRadius: 8,
                    padding: 14,
                    background: "#f8fafc",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between" }}>
                    <strong>{a.title}</strong>
                    <span className="status-badge">{a.announcement_type}</span>
                  </div>
                  <p style={{ margin: "8px 0", whiteSpace: "pre-wrap" }}>{a.message}</p>
                  <div style={{ fontSize: 12, color: "#64748b" }}>
                    {a.created_by_name} • {formatDateTime(a.created_at)}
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
