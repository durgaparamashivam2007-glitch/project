import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import ConfirmDeleteModal, {
  TrashIcon,
  getDeleteEligibility,
} from "../components/ConfirmDeleteModal";
import PaperDetailsModal, {
  formatDateTime,
} from "../components/PaperDetailsModal";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import {
  deleteQuestionPaper,
  downloadQuestionPaper,
  fetchPapers,
  fetchUploadMetadata,
} from "../services/api";

export default function UploadedPapersPage({
  mineOnly = false,
  pageTitle = "Uploaded Question Papers",
  pageDescription = "Search, filter, inspect details, and download uploaded question papers within your access scope.",
}) {
  const { user } = useAuth();
  const [papers, setPapers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [selectedPaper, setSelectedPaper] = useState(null);
  const [paperToDelete, setPaperToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const [search, setSearch] = useState("");
  const [classFilter, setClassFilter] = useState("");
  const [subjectFilter, setSubjectFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const [options, setOptions] = useState({
    classes: ["Class 10", "Class 12"],
    subjects: ["Mathematics", "Science", "Social Science", "English"],
    statuses: ["Uploaded", "Processing", "In review", "Approved", "Rejected"],
  });

  useEffect(() => {
    fetchUploadMetadata()
      .then((meta) =>
        setOptions({
          classes: meta.classes,
          subjects: meta.subjects,
          statuses: meta.statuses,
        })
      )
      .catch(() => {});
  }, []);

  const loadPapers = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await fetchPapers({
        search: search.trim(),
        class_name: classFilter,
        subject: subjectFilter,
        status: statusFilter,
        mine_only: mineOnly,
      });
      setPapers(data.items || []);
    } catch (err) {
      setError(err.message || "Failed to load uploaded question papers.");
    } finally {
      setLoading(false);
    }
  }, [search, classFilter, subjectFilter, statusFilter, mineOnly]);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadPapers();
    }, 200);
    return () => clearTimeout(timer);
  }, [loadPapers]);

  async function handleDownload(paper) {
    try {
      await downloadQuestionPaper(paper.id, paper.original_filename);
    } catch (err) {
      setError(err.message || "Unable to download file.");
    }
  }

  async function handleConfirmDelete(paper) {
    setError("");
    setSuccess("");
    setDeleting(true);
    try {
      const res = await deleteQuestionPaper(paper.id);
      setPaperToDelete(null);
      setPapers((prev) => prev.filter((p) => p.id !== paper.id));
      setSuccess(
        res?.message ||
          `Question paper '${paper.original_filename}' was removed from your active uploaded papers.`
      );
      await loadPapers();
    } catch (err) {
      setPaperToDelete(null);
      setError(err.message || "Failed to delete question paper.");
    } finally {
      setDeleting(false);
    }
  }

  function handleResetFilters() {
    setSearch("");
    setClassFilter("");
    setSubjectFilter("");
    setStatusFilter("");
  }

  const showTeacherUploadLink = user?.role === "Teacher";

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>
            {pageTitle} ({papers.length})
          </h1>
          <p>{pageDescription}</p>
        </div>
        {showTeacherUploadLink && (
          <Link to="/teacher/upload" className="btn btn-primary">
            Upload New Paper
          </Link>
        )}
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

      <div className="card">
        <div className="card-body" style={{ paddingBottom: 12 }}>
          <div className="filters-bar">
            <input
              type="text"
              className="form-control"
              placeholder="Search by paper name..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              aria-label="Search by paper name"
            />

            <select
              className="form-control"
              value={classFilter}
              onChange={(e) => setClassFilter(e.target.value)}
              aria-label="Filter by class"
            >
              <option value="">All Classes</option>
              {options.classes.map((cls) => (
                <option key={cls} value={cls}>
                  {cls}
                </option>
              ))}
            </select>

            <select
              className="form-control"
              value={subjectFilter}
              onChange={(e) => setSubjectFilter(e.target.value)}
              aria-label="Filter by subject"
            >
              <option value="">All Subjects</option>
              {options.subjects.map((sub) => (
                <option key={sub} value={sub}>
                  {sub}
                </option>
              ))}
            </select>

            <select
              className="form-control"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter by status"
            >
              <option value="">All Statuses</option>
              {options.statuses.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </div>
        </div>

        {loading ? (
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 10px" }} />
            <p>Loading question papers...</p>
          </div>
        ) : papers.length === 0 ? (
          <div className="empty-state">
            <h3>No question papers found</h3>
            <p>
              {search || classFilter || subjectFilter || statusFilter
                ? "Try clearing your search or filter selections."
                : "No question papers have been uploaded yet."}
            </p>
            {(search || classFilter || subjectFilter || statusFilter) && (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={handleResetFilters}
              >
                Reset Filters
              </button>
            )}
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Paper ID</th>
                  <th>Paper Name</th>
                  <th>Class</th>
                  <th>Subject</th>
                  <th>Academic Year</th>
                  <th>Examination Type</th>
                  <th>School</th>
                  <th>File Type</th>
                  <th>Upload Date</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {papers.map((paper) => (
                  <tr key={paper.id}>
                    <td>#{paper.id}</td>
                    <td>
                      <strong>{paper.original_filename}</strong>
                    </td>
                    <td>{paper.class_name}</td>
                    <td>{paper.subject}</td>
                    <td>{paper.academic_year}</td>
                    <td>{paper.examination_type}</td>
                    <td>{paper.school_name}</td>
                    <td>{paper.file_type}</td>
                    <td>{formatDateTime(paper.uploaded_at)}</td>
                    <td>
                      <StatusBadge status={paper.status} />
                    </td>
                    <td>
                      <div className="table-actions">
                        {(user?.role === "Teacher" ||
                          user?.role === "Platform Admin") && (
                          <Link
                            to={
                              user?.role === "Teacher"
                                ? `/teacher/extractions/${paper.id}`
                                : `/platform-admin/extractions/${paper.id}`
                            }
                            className="btn btn-primary btn-sm"
                          >
                            Extraction
                          </Link>
                        )}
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
                        {user?.role !== "HOD" && (() => {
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
