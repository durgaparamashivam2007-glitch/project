import React, { useEffect, useState } from "react";
import { formatDateTime } from "../../components/PaperDetailsModal";
import { useAuth } from "../../context/AuthContext";
import { fetchActivityLogs } from "../../services/api";

export default function ActivityLogsPage() {
  const { user } = useAuth();
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    fetchActivityLogs()
      .then((data) => {
        if (active) setLogs(data || []);
      })
      .catch((err) => {
        if (active) setError(err.message || "Failed to load activity logs.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const isPlatform = user?.role === "Platform Admin";

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>
            {isPlatform ? "Platform Activity Logs" : "School Activity Logs"}
          </h1>
          <p>
            {isPlatform
              ? "Audit trail of authentication, uploads, school administration, and review actions across the platform."
              : `Audit trail of activity recorded within ${user?.school_name || "your school"}.`}
          </p>
        </div>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <h2>Recent Audit Events ({logs.length})</h2>
        </div>

        {loading ? (
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 10px" }} />
            <p>Loading activity logs...</p>
          </div>
        ) : logs.length === 0 ? (
          <div className="empty-state">
            <h3>No activity recorded yet</h3>
            <p>Actions performed in the portal will appear here automatically.</p>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Action</th>
                  <th>Actor</th>
                  {isPlatform && <th>School</th>}
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((log) => (
                  <tr key={log.id}>
                    <td style={{ whiteSpace: "nowrap" }}>
                      {formatDateTime(log.created_at)}
                    </td>
                    <td>
                      <span className="role-badge">{log.action}</span>
                    </td>
                    <td>
                      <strong>{log.actor_name || "System"}</strong>
                      {log.actor_role && (
                        <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                          {log.actor_role}
                        </div>
                      )}
                    </td>
                    {isPlatform && <td>{log.school_name}</td>}
                    <td>{log.details}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
