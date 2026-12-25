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
  fetchTeacherOverview,
} from "../../services/api";

export default function TeacherDashboard() {
  const { user } = useAuth();
  const [overview, setOverview] = useState(null);
  const [myPapers, setMyPapers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [selectedPaper, setSelectedPaper] = useState(null);
  const [paperToDelete, setPaperToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  async function refreshDashboard() {
    const [ov, papersData] = await Promise.all([
      fetchTeacherOverview(),
      fetchPapers({ mine_only: true }),
    ]);
    setOverview(ov);
    setMyPapers(papersData.items || []);
  }

  useEffect(() => {
    let active = true;
    async function loadData() {
      setLoading(true);
      setError("");
      try {
        const [ov, papersData] = await Promise.all([
          fetchTeacherOverview(),
          fetchPapers({ mine_only: true }),
        ]);
        if (!active) return;
        setOverview(ov);
        setMyPapers(papersData.items || []);
      } catch (err) {
        if (active) setError(err.message || "Failed to load teacher dashboard.");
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

  const myStats = overview?.my_paper_stats || {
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
          <h1>Teacher Dashboard</h1>
          <p>
            Upload board question papers, track processing status, review
            extracted questions, and browse the approved question bank.
          </p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <Link to="/teacher/create-paper" className="btn btn-secondary">
            Create New Question Paper
          </Link>
          <Link to="/teacher/review-questions" className="btn btn-secondary">
            Review Extracted Questions
          </Link>
          <Link to="/teacher/upload" className="btn btn-primary">
            Upload Question Paper
          </Link>
        </div>
      </div>

      {error && (
        <div
          className="alert alert-error"
          role="alert"
          style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10 }}
        >
          <span>{error}</span>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => {
              setLoading(true);
              setError("");
              refreshDashboard()
                .catch((err) => setError(err.message || "Failed to load teacher dashboard."))
                .finally(() => setLoading(false));
            }}
          >
            Retry
          </button>
        </div>
      )}
      {success && (
        <div className="alert alert-success" role="status">
          {success}
        </div>
      )}

      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-label">My Uploaded Papers</div>
          <div className="stat-value">
            {loading ? "-" : overview?.my_papers_count ?? 0}
          </div>
        </div>
        <div className="stat-card stat-processing">
          <div className="stat-label">Papers Processing</div>
          <div className="stat-value">{loading ? "-" : myStats.processing}</div>
        </div>
        <div className="stat-card stat-review">
          <div className="stat-label">Questions Pending Review</div>
          <div className="stat-value">
            {loading ? "-" : overview?.extracted_pending_count ?? 0}
          </div>
        </div>
        <div className="stat-card stat-approved">
          <div className="stat-label">Approved Papers</div>
          <div className="stat-value">{loading ? "-" : myStats.approved}</div>
        </div>
        <div className="stat-card stat-approved">
          <div className="stat-label">Approved Question Bank</div>
          <div className="stat-value">
            {loading ? "-" : overview?.approved_bank_count ?? 0}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2>My Recent Uploaded Papers &amp; Processing Status</h2>
          <Link to="/teacher/my-papers" className="btn btn-secondary btn-sm">
            View All My Papers
          </Link>
        </div>

        {loading ? (
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 10px" }} />
            <p>Loading your uploaded papers...</p>
          </div>
        ) : myPapers.length === 0 ? (
          <div className="empty-state">
            <h3>You have not uploaded any question papers yet</h3>
            <p>
              Upload a Tamil Nadu State Board PDF, JPG, or PNG question paper to
              get started.
            </p>
            <Link to="/teacher/upload" className="btn btn-primary">
              Upload Question Paper
            </Link>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Paper Name</th>
                  <th>Class</th>
                  <th>Subject</th>
                  <th>Uploaded Date</th>
                  <th>Processing Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {myPapers.slice(0, 8).map((paper) => (
                  <tr key={paper.id}>
                    <td>
                      <strong>{paper.original_filename}</strong>
                    </td>
                    <td>{paper.class_name}</td>
                    <td>{paper.subject}</td>
                    <td>{formatDateTime(paper.uploaded_at)}</td>
                    <td>
                      <StatusBadge status={paper.status} />
                    </td>
                    <td>
                      <div className="table-actions">
                        <Link
                          to={`/teacher/extractions/${paper.id}`}
                          className="btn btn-primary btn-sm"
                        >
                          Extraction
                        </Link>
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
