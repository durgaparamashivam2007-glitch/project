import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import ConfirmDeleteModal, {
  TrashIcon,
  getDeleteEligibility,
} from "../../components/ConfirmDeleteModal";
import PaperDetailsModal, {
  formatDateTime,
} from "../../components/PaperDetailsModal";
import StatusBadge from "../../components/StatusBadge";
import { useAuth } from "../../context/AuthContext";
import {
  deleteQuestionPaper,
  downloadQuestionPaper,
  fetchPapers,
  fetchSchoolAdminOverview,
} from "../../services/api";

export default function SchoolAdminDashboard() {
  const { user } = useAuth();
  const [overview, setOverview] = useState(null);
  const [papers, setPapers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [selectedPaper, setSelectedPaper] = useState(null);
  const [paperToDelete, setPaperToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  async function refreshDashboard() {
    const [ov, paperList] = await Promise.all([
      fetchSchoolAdminOverview(),
      fetchPapers(),
    ]);
    setOverview(ov);
    setPapers(paperList.items || []);
  }

  useEffect(() => {
    let active = true;
    async function loadData() {
      setLoading(true);
      setError("");
      try {
        const [ov, paperList] = await Promise.all([
          fetchSchoolAdminOverview(),
          fetchPapers(),
        ]);
        if (!active) return;
        setOverview(ov);
        setPapers(paperList.items || []);
      } catch (err) {
        if (active) setError(err.message || "Failed to load school overview.");
      } finally {
        if (active) setLoading(false);
      }
    }
    loadData();
    return () => {
      active = false;
    };
  }, []);

  async function handleConfirmDelete(paper) {
    setError("");
    setSuccess("");
    setDeleting(true);
    try {
      const res = await deleteQuestionPaper(paper.id);
      setPaperToDelete(null);
      setSuccess(
        res?.message ||
          `Question paper '${paper.original_filename}' was deleted successfully.`
      );
      await refreshDashboard();
    } catch (err) {
      setPaperToDelete(null);
      setError(err.message || "Failed to delete question paper.");
    } finally {
      setDeleting(false);
    }
  }

  async function handleDownload(paper) {
    try {
      await downloadQuestionPaper(paper.id, paper.original_filename);
    } catch (err) {
      setError(err.message || "Failed to download question paper.");
    }
  }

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
          <h1>School Admin Dashboard</h1>
          <p>
            {overview?.school_name
              ? `School-level management for ${overview.school_name}`
              : "School-level overview, user accounts, and uploaded papers."}
          </p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <Link to="/school-admin/users" className="btn btn-primary">
            Manage Teachers &amp; HODs
          </Link>
          <Link to="/school-admin/activity" className="btn btn-secondary">
            View School Activity
          </Link>
        </div>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}
      {success && (
        <div className="alert alert-success" role="status">
          {success}
        </div>
      )}

      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-label">School Teachers</div>
          <div className="stat-value">
            {loading ? "-" : overview?.teacher_count ?? 0}
          </div>
        </div>
        <div className="stat-card stat-processing">
          <div className="stat-label">School HODs</div>
          <div className="stat-value">
            {loading ? "-" : overview?.hod_count ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">School Uploaded Papers</div>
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
          <h2>Recent Papers Uploaded by Your School</h2>
          <Link to="/school-admin/papers" className="btn btn-secondary btn-sm">
            View All School Papers
          </Link>
        </div>

        {loading ? (
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 10px" }} />
            <p>Loading school papers...</p>
          </div>
        ) : papers.length === 0 ? (
          <div className="empty-state">
            <h3>No papers uploaded by this school yet</h3>
            <p>
              Papers submitted by Teachers in your school will appear here
              automatically.
            </p>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Paper Name</th>
                  <th>Class</th>
                  <th>Subject</th>
                  <th>Uploaded By</th>
                  <th>Uploaded Date</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {papers.slice(0, 8).map((paper) => (
                  <tr key={paper.id}>
                    <td>
                      <strong>{paper.original_filename}</strong>
                    </td>
                    <td>{paper.class_name}</td>
                    <td>{paper.subject}</td>
                    <td>{paper.uploaded_by_name}</td>
                    <td>{formatDateTime(paper.uploaded_at)}</td>
                    <td>
                      <StatusBadge status={paper.status} />
                    </td>
                    <td>
                      <div className="table-actions">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => setSelectedPaper(paper)}
                        >
                          Details
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleDownload(paper)}
                        >
                          Download
                        </button>
                        {(() => {
                          const { canDelete, reason } = getDeleteEligibility(
                            paper,
                            user
                          );
                          return (
                            <button
                              type="button"
                              className="btn btn-danger-outline btn-sm"
                              disabled={!canDelete}
                              title={canDelete ? "Delete question paper" : reason}
                              onClick={() => setPaperToDelete(paper)}
                            >
                              <TrashIcon />
                              <span>Delete</span>
                            </button>
                          );
                        })()}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <PaperDetailsModal
        paper={selectedPaper}
        onClose={() => setSelectedPaper(null)}
        onDownload={handleDownload}
      />

      <ConfirmDeleteModal
        paper={paperToDelete}
        deleting={deleting}
        onCancel={() => setPaperToDelete(null)}
        onConfirm={handleConfirmDelete}
      />
    </div>
  );
}
