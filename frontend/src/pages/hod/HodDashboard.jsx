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
            Final approval overview for <strong>newly generated question papers</strong>{" "}
            submitted by teachers in <strong>{overview?.school_name || "your school"}</strong>.
            (Uploaded/digitised OCR verification is handled directly by Teachers.)
          </p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <Link to="/hod/paper-approvals" className="btn btn-primary">
            Open Paper Approvals
          </Link>
          <Link to="/hod/model-papers" className="btn btn-secondary">
            Model Examination Papers
          </Link>
          <Link to="/hod/question-bank" className="btn btn-secondary">
            Question Bank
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
          <div className="stat-label">Pending Paper Approvals</div>
          <div className="stat-value">
            {loading ? "-" : overview?.pending_paper_approvals ?? 0}
          </div>
        </div>
        <div className="stat-card stat-processing">
          <div className="stat-label">Returned for Correction</div>
          <div className="stat-value">
            {loading ? "-" : overview?.returned_papers ?? 0}
          </div>
        </div>
        <div className="stat-card stat-approved">
          <div className="stat-label">Approved Papers</div>
          <div className="stat-value">
            {loading ? "-" : overview?.approved_papers ?? 0}
          </div>
        </div>
        <div className="stat-card stat-rejected">
          <div className="stat-label">Rejected Papers</div>
          <div className="stat-value">
            {loading ? "-" : overview?.rejected_papers ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Approval Rate</div>
          <div className="stat-value">
            {loading ? "-" : `${overview?.paper_approval_rate ?? 0}%`}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2>Workflow Responsibility Guide</h2>
          <Link to="/hod/paper-approvals" className="btn btn-secondary btn-sm">
            Review Submitted Papers
          </Link>
        </div>
        <div className="card-body">
          <p style={{ marginTop: 0, fontSize: 13.5, color: "#334155" }}>
            This queue contains <strong>only newly generated question papers</strong>{" "}
            from all three generation methods:
          </p>
          <ul style={{ marginBottom: 0, fontSize: 13.5, color: "#334155" }}>
            <li><strong>Option 1:</strong> Previous Question Paper-Based Generation</li>
            <li><strong>Option 2:</strong> Select Approved Questions</li>
            <li><strong>Option 3:</strong> Syllabus and Blueprint-Based Generation</li>
          </ul>
          <p style={{ marginBottom: 0, marginTop: 10, fontSize: 12.5, color: "#64748b" }}>
            Note: OCR extraction review and doubtful digitised question verification
            are completed directly by Teachers and are intentionally excluded from this
            HOD approval queue.
          </p>
        </div>
      </div>
    </div>
  );
}
