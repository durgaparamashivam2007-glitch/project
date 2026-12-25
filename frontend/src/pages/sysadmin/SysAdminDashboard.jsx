import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { formatDateTime } from "../../components/PaperDetailsModal";
import { fetchSysAdminOverview } from "../../services/api";

export default function SysAdminDashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchSysAdminOverview()
      .then((res) => setData(res))
      .catch((err) => setError(err.message || "Failed to load system overview."))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="empty-state">
        <div className="spinner" />
        <p>Loading System Administrator dashboard...</p>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>System Administrator Overview</h1>
          <p>
            Technical owner portal for monitoring platform health, reported issues,
            feedback, updates, and server error logs.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <Link to="/sysadmin/issues" className="btn btn-primary">
            Manage Issues
          </Link>
          <Link to="/sysadmin/announcements" className="btn btn-secondary">
            Post Update
          </Link>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {data && (
        <>
          <div className="stats-grid" style={{ marginBottom: 20 }}>
            <div className="stat-card">
              <div className="stat-label">Total Registered Users</div>
              <div className="stat-value">{data.total_users}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Total Schools</div>
              <div className="stat-value">{data.total_schools}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Total Reported Issues</div>
              <div className="stat-value">{data.total_issues}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Issues In Progress</div>
              <div className="stat-value">{data.in_progress_issues}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Resolved Issues</div>
              <div className="stat-value">{data.resolved_issues}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Pending Feedback</div>
              <div className="stat-value">{data.pending_feedback}</div>
            </div>
          </div>

          <div className="card" style={{ marginBottom: 20 }}>
            <div className="card-header">
              <h2>API &amp; Database Health</h2>
            </div>
            <div className="card-body">
              <div className="detail-grid">
                <div>
                  <div className="detail-item-label">Database Dialect</div>
                  <div className="detail-item-value">
                    {data.database?.dialect || "Unknown"}
                  </div>
                </div>
                <div>
                  <div className="detail-item-label">Database Status</div>
                  <div className="detail-item-value">
                    {data.database?.connected ? "Connected" : "Disconnected"} (
                    {data.database?.detail})
                  </div>
                </div>
                <div>
                  <div className="detail-item-label">New Issues</div>
                  <div className="detail-item-value">{data.new_issues}</div>
                </div>
                <div>
                  <div className="detail-item-label">Total Feedback Received</div>
                  <div className="detail-item-value">{data.total_feedback}</div>
                </div>
              </div>
            </div>
          </div>

          <div className="card">
            <div
              className="card-header"
              style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
            >
              <h2>Recent System Errors</h2>
              <Link to="/sysadmin/monitoring" className="btn btn-secondary">
                View Full Log
              </Link>
            </div>
            <div className="card-body">
              {!data.recent_errors?.length ? (
                <div className="empty-state">
                  <p>No unhandled backend errors logged.</p>
                </div>
              ) : (
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Timestamp</th>
                        <th>Method</th>
                        <th>Path</th>
                        <th>Type</th>
                        <th>Message</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.recent_errors.map((errItem) => (
                        <tr key={errItem.id}>
                          <td>{formatDateTime(errItem.created_at)}</td>
                          <td>{errItem.method}</td>
                          <td>{errItem.path}</td>
                          <td>{errItem.error_type}</td>
                          <td>{errItem.message}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
