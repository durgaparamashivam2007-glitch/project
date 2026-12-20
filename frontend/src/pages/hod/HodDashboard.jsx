import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchHodOverview } from "../../services/api";

export default function HodDashboard() {
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    fetchHodOverview()
      .then((data) => {
        if (active) setOverview(data);
      })
      .catch((err) => {
        if (active) setError(err.message || "Failed to load HOD dashboard.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>HOD Dashboard</h1>
          <p>
            Department-level academic review and approval overview for{" "}
            <strong>{overview?.school_name || "your school"}</strong>.
          </p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <Link to="/hod/question-bank" className="btn btn-secondary">
            Question Bank
          </Link>
          <Link to="/hod/pending-reviews" className="btn btn-primary">
            Open Pending Reviews
          </Link>
        </div>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      <div className="stats-grid">
        <div className="stat-card stat-review">
          <div className="stat-label">Submitted for Review</div>
          <div className="stat-value">
            {loading ? "-" : overview?.submitted_reviews ?? 0}
          </div>
        </div>
        <div className="stat-card stat-approved">
          <div className="stat-label">Approved Questions</div>
          <div className="stat-value">
            {loading ? "-" : overview?.approved_questions ?? 0}
          </div>
        </div>
        <div className="stat-card stat-rejected">
          <div className="stat-label">Rejected Questions</div>
          <div className="stat-value">
            {loading ? "-" : overview?.rejected_questions ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Total Submitted Questions</div>
          <div className="stat-value">
            {loading ? "-" : overview?.total_questions ?? 0}
          </div>
        </div>
        <div className="stat-card stat-processing">
          <div className="stat-label">Approval Rate</div>
          <div className="stat-value">
            {loading ? "-" : `${overview?.approval_rate ?? 0}%`}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2>Department Subject-Wise Approval Statistics</h2>
          <Link to="/hod/pending-reviews" className="btn btn-secondary btn-sm">
            Review Submitted Questions
          </Link>
        </div>

        {loading ? (
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 10px" }} />
            <p>Loading department statistics...</p>
          </div>
        ) : !overview?.subject_breakdown?.length ? (
          <div className="empty-state">
            <h3>No submitted questions awaiting department review</h3>
            <p>
              Once Teachers submit extracted questions from uploaded papers,
              subject-wise approval counts will appear here.
            </p>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Subject</th>
                  <th>Pending Review</th>
                  <th>Approved</th>
                  <th>Rejected</th>
                </tr>
              </thead>
              <tbody>
                {overview.subject_breakdown.map((row) => (
                  <tr key={row.subject}>
                    <td>
                      <strong>{row.subject}</strong>
                    </td>
                    <td>{row.pending_count}</td>
                    <td>{row.approved_count}</td>
                    <td>{row.rejected_count}</td>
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
