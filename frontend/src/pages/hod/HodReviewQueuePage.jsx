import React, { useCallback, useEffect, useState } from "react";
import OriginalPageViewer from "../../components/OriginalPageViewer";
import { formatDateTime } from "../../components/PaperDetailsModal";
import {
  approveQuestion,
  fetchQuestions,
  rejectQuestion,
} from "../../services/api";

const SUBJECTS = ["Mathematics", "Science", "Social Science", "English"];

export default function HodReviewQueuePage({
  statusFilter = "Submitted",
  title = "Pending Reviews",
  description = "Review questions submitted by teachers and approve or reject them with feedback.",
}) {
  const [questions, setQuestions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [subjectFilter, setSubjectFilter] = useState("");
  const [search, setSearch] = useState("");
  const [commentMap, setCommentMap] = useState({});
  const [busyId, setBusyId] = useState(null);
  const [previewQuestion, setPreviewQuestion] = useState(null);
  const [previewPage, setPreviewPage] = useState(1);

  const loadQuestions = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await fetchQuestions({
        status: statusFilter,
        subject: subjectFilter,
        search: search.trim(),
      });
      setQuestions(data || []);
    } catch (err) {
      setError(err.message || "Failed to load review queue.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, subjectFilter, search]);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadQuestions();
    }, 200);
    return () => clearTimeout(timer);
  }, [loadQuestions]);

  async function handleApprove(q) {
    setError("");
    setSuccess("");
    setBusyId(q.id);
    try {
      const comment = commentMap[q.id] || "";
      await approveQuestion(q.id, comment);
      setSuccess(
        `Approved ${q.question_number} from '${q.paper_name}'. It is now available in the Approved Question Bank.`
      );
      setQuestions((prev) => prev.filter((item) => item.id !== q.id));
    } catch (err) {
      setError(err.message || "Failed to approve question.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleReject(q) {
    setError("");
    setSuccess("");
    const comment = (commentMap[q.id] || "").trim();
    if (comment.length < 3) {
      setError(
        `Please enter a rejection comment (at least 3 characters) before rejecting ${q.question_number}.`
      );
      return;
    }

    setBusyId(q.id);
    try {
      await rejectQuestion(q.id, comment);
      setSuccess(
        `Rejected ${q.question_number} with review comment. The teacher can revise and re-submit.`
      );
      setQuestions((prev) => prev.filter((item) => item.id !== q.id));
    } catch (err) {
      setError(err.message || "Failed to reject question.");
    } finally {
      setBusyId(null);
    }
  }

  const isPendingView = statusFilter === "Submitted";

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>{title}</h1>
          <p>{description}</p>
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

      <div className="card">
        <div className="card-body" style={{ paddingBottom: 12 }}>
          <div className="filters-bar" style={{ gridTemplateColumns: "2fr 1fr" }}>
            <input
              type="text"
              className="form-control"
              placeholder="Search question text..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <select
              className="form-control"
              value={subjectFilter}
              onChange={(e) => setSubjectFilter(e.target.value)}
            >
              <option value="">All Subjects</option>
              {SUBJECTS.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>
        </div>

        {loading ? (
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 10px" }} />
            <p>Loading questions...</p>
          </div>
        ) : questions.length === 0 ? (
          <div className="empty-state">
            <h3>No questions in {title}</h3>
            <p>
              {isPendingView
                ? "There are currently no questions submitted by teachers awaiting HOD approval."
                : `No questions have status '${statusFilter}' yet.`}
            </p>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Paper &amp; Q.No</th>
                  <th>Question Details</th>
                  <th>Chapter / Topic</th>
                  {isPendingView ? (
                    <th>HOD Comment &amp; Decision</th>
                  ) : (
                    <>
                      <th>HOD Decision Comment</th>
                      <th>Approved / Rejected By</th>
                    </>
                  )}
                </tr>
              </thead>
              <tbody>
                {questions.map((q) => (
                  <tr key={q.id}>
                    <td style={{ minWidth: 160 }}>
                      <strong>{q.question_number}</strong>
                      <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                        {q.paper_name}
                      </div>
                      <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                        {q.class_name} • {q.subject}
                        {q.page_number ? ` • Page ${q.page_number}` : ""}
                      </div>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        style={{ marginTop: 6 }}
                        onClick={() => {
                          setPreviewQuestion(q);
                          setPreviewPage(q.page_number || 1);
                        }}
                      >
                        View Source Page
                      </button>
                    </td>

                    <td style={{ minWidth: 280 }}>
                      <div>{q.question_text}</div>
                      {q.options?.length > 0 && (
                        <div style={{ fontSize: 12.5, marginTop: 4, color: "var(--text-secondary)" }}>
                          {q.options.map((opt, idx) => (
                            <span key={idx} style={{ marginRight: 10 }}>
                              <strong>{opt.label}</strong> {opt.text}
                            </span>
                          ))}
                        </div>
                      )}
                      {q.subquestions?.length > 0 && (
                        <div style={{ fontSize: 12.5, marginTop: 4, color: "var(--text-secondary)" }}>
                          {q.subquestions.map((sub, idx) => (
                            <div key={idx}>
                              <strong>{sub.label}</strong> {sub.text}
                            </div>
                          ))}
                        </div>
                      )}
                      {q.has_or_alternative && q.or_alternative_text && (
                        <div style={{ fontSize: 12.5, marginTop: 4, color: "#92400e" }}>
                          <strong>OR:</strong> {q.or_alternative_text}
                        </div>
                      )}
                      <div
                        style={{
                          fontSize: 12,
                          color: "var(--text-secondary)",
                          marginTop: 5,
                        }}
                      >
                        {q.marks} Marks • {q.question_type}
                        {q.teacher_notes
                          ? ` • Teacher note: ${q.teacher_notes}`
                          : ""}
                      </div>
                      {q.submitted_by_name && (
                        <div style={{ fontSize: 11.5, color: "var(--text-muted)", marginTop: 3 }}>
                          Submitted by {q.submitted_by_name} •{" "}
                          {formatDateTime(q.submitted_at)}
                        </div>
                      )}
                    </td>

                    <td style={{ minWidth: 140 }}>
                      {q.ai_suggested_chapter || q.ai_suggested_topic || q.ai_difficulty ? (
                        <div>
                          <div>{q.ai_suggested_chapter || "-"}</div>
                          <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                            {q.ai_suggested_topic || ""}
                            {q.ai_difficulty ? ` (${q.ai_difficulty})` : ""}
                          </div>
                        </div>
                      ) : (
                        <span style={{ color: "var(--text-muted)", fontSize: 12 }}>
                          Not tagged yet
                        </span>
                      )}
                    </td>

                    {isPendingView ? (
                      <td style={{ minWidth: 260 }}>
                        <input
                          type="text"
                          className="form-control"
                          style={{ marginBottom: 8 }}
                          placeholder="Review comment (required for rejection)"
                          value={commentMap[q.id] || ""}
                          onChange={(e) =>
                            setCommentMap({
                              ...commentMap,
                              [q.id]: e.target.value,
                            })
                          }
                          disabled={busyId === q.id}
                        />
                        <div className="table-actions">
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            disabled={busyId === q.id}
                            onClick={() => handleApprove(q)}
                          >
                            Approve Question
                          </button>
                          <button
                            type="button"
                            className="btn btn-danger-outline btn-sm"
                            disabled={busyId === q.id}
                            onClick={() => handleReject(q)}
                          >
                            Reject with Comment
                          </button>
                        </div>
                      </td>
                    ) : (
                      <>
                        <td>{q.hod_comment || "-"}</td>
                        <td style={{ whiteSpace: "nowrap" }}>
                          <div>{q.reviewed_by_name || "-"}</div>
                          <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                            {formatDateTime(q.reviewed_at)}
                          </div>
                        </td>
                      </>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {previewQuestion && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-panel" style={{ maxWidth: 820 }}>
            <div className="modal-header">
              <h3>
                Source Paper Preview — {previewQuestion.question_number}
              </h3>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setPreviewQuestion(null)}
              >
                Close
              </button>
            </div>
            <div className="modal-body">
              <OriginalPageViewer
                paperId={previewQuestion.paper_id}
                paperName={previewQuestion.paper_name}
                pageNumber={previewPage}
                totalPages={Math.max(previewPage, previewQuestion.page_number || 1)}
                onPageChange={setPreviewPage}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
