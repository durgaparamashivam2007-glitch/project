import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchPlatformOverview } from "../../services/api";

export default function PlatformAdminDashboard() {
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    fetchPlatformOverview()
      .then((data) => {
        if (active) setOverview(data);
      })
      .catch((err) => {
        if (active) setError(err.message || "Failed to load platform overview.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const stats = overview?.paper_stats || {
    total_uploaded: 0,
    processing: 0,
    under_review: 0,
    approved: 0,
    rejected: 0,
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Platform Admin Dashboard</h1>
          <p>
            Platform-wide governance across participating schools, registered
            users, question sharing policies, and upload statistics.
          </p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <Link to="/platform-admin/schools" className="btn btn-secondary">
            Manage Schools
          </Link>
          <Link to="/platform-admin/users" className="btn btn-primary">
            Manage Platform Users
          </Link>
        </div>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-label">Registered Schools</div>
          <div className="stat-value">
            {loading
              ? "-"
              : `${overview?.total_schools ?? 0} / ${overview?.max_schools ?? 3}`}
          </div>
        </div>
        <div className="stat-card stat-processing">
          <div className="stat-label">Platform Users</div>
          <div className="stat-value">
            {loading ? "-" : overview?.total_users ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Total Uploaded Papers</div>
          <div className="stat-value">{loading ? "-" : stats.total_uploaded}</div>
        </div>
        <div className="stat-card stat-review">
          <div className="stat-label">Processing / In Review</div>
          <div className="stat-value">
            {loading ? "-" : stats.processing + stats.under_review}
          </div>
        </div>
        <div className="stat-card stat-approved">
          <div className="stat-label">Approved Papers</div>
          <div className="stat-value">{loading ? "-" : stats.approved}</div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2>Participating Schools Overview</h2>
          <Link to="/platform-admin/sharing" className="btn btn-secondary btn-sm">
            Configure Question Sharing
          </Link>
        </div>

        {loading ? (
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 10px" }} />
            <p>Loading participating schools...</p>
          </div>
        ) : !overview?.schools_summary?.length ? (
          <div className="empty-state">
            <h3>No participating schools registered</h3>
            <p>Register up to 3 schools to begin onboarding users and papers.</p>
            <Link to="/platform-admin/schools" className="btn btn-primary">
              Register School
            </Link>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>School ID</th>
                  <th>School Name</th>
                  <th>Users</th>
                  <th>Total Papers</th>
                  <th>Uploaded</th>
                  <th>Processing</th>
                  <th>In Review</th>
                  <th>Approved</th>
                  <th>Rejected</th>
                  <th>Question Sharing</th>
                </tr>
              </thead>
              <tbody>
                {overview.schools_summary.map((s) => (
                  <tr key={s.school_id}>
                    <td>#{s.school_id}</td>
                    <td>
                      <strong>{s.school_name}</strong>
                    </td>
                    <td>{s.user_count}</td>
                    <td>{s.total_papers}</td>
                    <td>{s.uploaded_count}</td>
                    <td>{s.processing_count}</td>
                    <td>{s.in_review_count}</td>
                    <td>{s.approved_count}</td>
                    <td>{s.rejected_count}</td>
                    <td>
                      <span
                        className={`status-badge ${
                          s.sharing_enabled ? "status-approved" : "status-uploaded"
                        }`}
                      >
                        {s.sharing_enabled ? "Enabled" : "Disabled"}
                      </span>
                    </td>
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
