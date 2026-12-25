import React, { useCallback, useEffect, useState } from "react";
import { formatDateTime } from "../../components/PaperDetailsModal";
import {
  downloadGeneratedPaperExport,
  downloadGeneratedPaperImages,
  fetchGeneratedPaperDetail,
  fetchGeneratedPapers,
  submitHodPaperDecision,
} from "../../services/api";

const STATUS_TABS = [
  "Pending HOD Approval",
  "Returned for Correction",
  "Approved",
  "Rejected",
  "All",
];

function statusBadgeClass(status) {
  if (status === "Approved") return "status-badge status-approved";
  if (status === "Rejected") return "status-badge status-rejected";
  if (status === "Pending HOD Approval") return "status-badge status-review";
  if (status === "Returned for Correction") return "status-badge status-processing";
  return "status-badge";
}

function modeLabel(mode) {
  if (mode === "previous_papers") return "Option 1: Previous Papers (AI)";
  if (mode === "ai_syllabus") return "Option 2: Syllabus & Blueprint (AI)";
  if (mode === "manual") return "Manual: Create From Scratch";
  if (mode === "question_bank") return "Legacy: Question Bank Paper";
  return mode || "Standard";
}

export default function HodPaperApprovalsPage() {
  const [papers, setPapers] = useState([]);
  const [activeTab, setActiveTab] = useState("Pending HOD Approval");
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [comment, setComment] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadList = useCallback(async () => {
    setLoadingList(true);
    setError("");
    try {
      const data = await fetchGeneratedPapers();
      setPapers(data || []);
    } catch (err) {
      setError(err.message || "Failed to load submitted question papers.");
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    loadList();
  }, [loadList]);

  const loadDetail = useCallback(async (id) => {
    if (!id) {
      setDetail(null);
      return;
    }
    setLoadingDetail(true);
    setError("");
    try {
      const data = await fetchGeneratedPaperDetail(id);
      setDetail(data);
    } catch (err) {
      setError(err.message || "Failed to load question paper preview.");
      setDetail(null);
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    loadDetail(selectedId);
  }, [selectedId, loadDetail]);

  const filtered = papers.filter((p) =>
    activeTab === "All" ? true : (p.paper_status || "Draft") === activeTab
  );

  async function handleDecision(decision) {
    if (!detail) return;
    setError("");
    setSuccess("");
    if (
      (decision === "Rejected" || decision === "Returned for Correction") &&
      comment.trim().length < 3
    ) {
      setError(
        `Please enter feedback or a reason before marking the paper as '${decision}'.`
      );
      return;
    }
    if (
      !window.confirm(
        `Confirm decision: mark '${detail.paper_heading}' as "${decision}"?`
      )
    ) {
      return;
    }
    setSubmitting(true);
    try {
      const updated = await submitHodPaperDecision(detail.id, {
        decision,
        comment: comment.trim(),
      });
      setDetail(updated);
      setComment("");
      setSuccess(`Question paper marked as "${decision}" successfully.`);
      loadList();
    } catch (err) {
      setError(err.message || "Failed to submit HOD decision.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleExport(fmt) {
    if (!detail) return;
    setError("");
    try {
      if (fmt === "png" || fmt === "jpg") {
        await downloadGeneratedPaperImages(detail.id, fmt);
      } else {
        await downloadGeneratedPaperExport(
          detail.id,
          fmt,
          `${detail.paper_heading}.${fmt}`
        );
      }
    } catch (err) {
      setError(err.message || `Failed to export ${fmt.toUpperCase()}.`);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Question Paper Approvals</h1>
          <p>
            Review complete question papers submitted by teachers across all
            generation methods. Approve, reject with a reason, or return for
            correction with feedback.
          </p>
        </div>
        <button type="button" className="btn btn-secondary" onClick={loadList}>
          Refresh List
        </button>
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

      <div className="builder-step-tabs" role="tablist" style={{ marginBottom: 16 }}>
        {STATUS_TABS.map((tab) => {
          const count = papers.filter((p) =>
            tab === "All" ? true : (p.paper_status || "Draft") === tab
          ).length;
          return (
            <button
              key={tab}
              type="button"
              className={`step-tab ${activeTab === tab ? "active" : ""}`}
              onClick={() => setActiveTab(tab)}
            >
              {tab} ({count})
            </button>
          );
        })}
      </div>

      <div className="selector-split-grid">
        {/* Left: List of papers */}
        <div className="card">
          <div className="card-header">
            <h2>{activeTab} Papers</h2>
          </div>
          {loadingList ? (
            <div className="empty-state">
              <div className="spinner" style={{ margin: "0 auto 8px" }} />
              <p>Loading papers...</p>
            </div>
          ) : filtered.length === 0 ? (
            <div className="empty-state">
              <p>No question papers in &ldquo;{activeTab}&rdquo;.</p>
            </div>
          ) : (
            <div style={{ display: "grid", gap: 8, padding: 12 }}>
              {filtered.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setSelectedId(p.id)}
                  style={{
                    textAlign: "left",
                    padding: 12,
                    borderRadius: 8,
                    border: `1.5px solid ${
                      selectedId === p.id ? "#2563eb" : "#e2e8f0"
                    }`,
                    background: selectedId === p.id ? "#eff6ff" : "#ffffff",
                    cursor: "pointer",
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      gap: 8,
                      alignItems: "center",
                    }}
                  >
                    <strong>{p.paper_heading}</strong>
                    <span className={statusBadgeClass(p.paper_status)}>
                      {p.paper_status || "Draft"}
                    </span>
                  </div>
                  <div style={{ fontSize: 12.5, color: "#475569", marginTop: 4 }}>
                    {p.class_name}
                    {p.group_name ? ` (${p.group_name})` : ""} • {p.subject} •{" "}
                    {p.max_marks} Marks
                  </div>
                  <div style={{ fontSize: 12, color: "#64748b", marginTop: 2 }}>
                    {modeLabel(p.generation_mode)} • By {p.created_by_name}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Right: Full preview + HOD action box */}
        <div className="card">
          <div className="card-header">
            <h2>Paper Preview &amp; HOD Decision</h2>
            {detail && (
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={!detail.marks_valid}
                  onClick={() => handleExport("pdf")}
                >
                  PDF
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={!detail.marks_valid}
                  onClick={() => handleExport("docx")}
                >
                  DOCX
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={!detail.marks_valid}
                  onClick={() => handleExport("png")}
                >
                  PNG
                </button>
              </div>
            )}
          </div>
          <div className="card-body">
            {!selectedId ? (
              <div className="empty-state">
                <p>Select a question paper from the list to inspect and review.</p>
              </div>
            ) : loadingDetail ? (
              <div className="empty-state">
                <div className="spinner" style={{ margin: "0 auto 8px" }} />
                <p>Loading full paper preview...</p>
              </div>
            ) : !detail ? (
              <div className="empty-state">
                <p>Could not load selected paper.</p>
              </div>
            ) : (
              <div>
                <div
                  style={{
                    background: "#f8fafc",
                    border: "1px solid #cbd5e1",
                    borderRadius: 8,
                    padding: 12,
                    marginBottom: 14,
                    fontSize: 13,
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
                    <h3 style={{ margin: 0 }}>{detail.paper_heading}</h3>
                    <span className={statusBadgeClass(detail.paper_status)}>
                      {detail.paper_status}
                    </span>
                  </div>
                  <div style={{ marginTop: 6, color: "#334155" }}>
                    <strong>Class:</strong> {detail.class_name}
                    {detail.group_name ? ` (${detail.group_name})` : ""} •{" "}
                    <strong>Subject:</strong> {detail.subject} •{" "}
                    <strong>Marks:</strong> {detail.calculated_total_marks} /{" "}
                    {detail.max_marks} • <strong>Duration:</strong>{" "}
                    {detail.duration}
                  </div>
                  <div style={{ marginTop: 4, color: "#475569" }}>
                    <strong>Method:</strong> {modeLabel(detail.generation_mode)}
                    {detail.blueprint_id ? ` • Blueprint #${detail.blueprint_id}` : ""}
                    {detail.syllabus_id ? ` • Syllabus #${detail.syllabus_id}` : ""}
                    {detail.submitted_by_name
                      ? ` • Submitted by ${detail.submitted_by_name} (${formatDateTime(detail.submitted_at)})`
                      : ""}
                  </div>
                </div>

                {/* Sections & Questions */}
                <div style={{ maxHeight: 420, overflowY: "auto", marginBottom: 14 }}>
                  {detail.sections?.map((sec) => {
                    const isCustom = [
                      "ai_syllabus",
                      "manual",
                      "previous_papers",
                    ].includes(detail.generation_mode);
                    return (
                      <div key={sec.id} style={{ marginBottom: 14 }}>
                        <div className="preview-section-banner">
                          <span>
                            {sec.section_name} — {sec.question_type}
                          </span>
                          <span>
                            {sec.num_questions} × {sec.marks_per_question} ={" "}
                            {sec.section_total_marks} Marks
                          </span>
                        </div>
                        {isCustom
                          ? sec.custom_questions?.map((q) => (
                              <div
                                key={q.id}
                                style={{
                                  borderBottom: "1px dashed #e2e8f0",
                                  padding: "8px 0",
                                  fontSize: 13.5,
                                }}
                              >
                                <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                                  <div>
                                    <strong>Q{q.sequential_number}.</strong>{" "}
                                    {q.question_text}
                                    {q.options?.length > 0 && (
                                      <div className="mcq-options-grid" style={{ marginTop: 4 }}>
                                        {q.options.map((opt, idx) => (
                                          <div key={idx} style={{ fontSize: 12.5 }}>
                                            <strong>{opt.label}</strong> {opt.text}
                                          </div>
                                        ))}
                                      </div>
                                    )}
                                    {q.or_alternative_text && (
                                      <div style={{ marginTop: 4, color: "#475569", fontSize: 13 }}>
                                        <strong>(OR)</strong> {q.or_alternative_text}
                                      </div>
                                    )}
                                  </div>
                                  <strong>[{q.marks}M]</strong>
                                </div>
                              </div>
                            ))
                          : sec.items?.map((item) => (
                              <div
                                key={item.id}
                                style={{
                                  borderBottom: "1px dashed #e2e8f0",
                                  padding: "8px 0",
                                  fontSize: 13.5,
                                }}
                              >
                                <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                                  <div>
                                    <strong>Q{item.sequential_number}.</strong>{" "}
                                    {item.question?.question_text}
                                    {item.or_question && (
                                      <div style={{ marginTop: 4, color: "#475569", fontSize: 13 }}>
                                        <strong>(OR)</strong>{" "}
                                        {item.or_question.question_text}
                                      </div>
                                    )}
                                  </div>
                                  <strong>[{item.marks}M]</strong>
                                </div>
                              </div>
                            ))}
                      </div>
                    );
                  })}
                </div>

                {/* HOD Action Controls */}
                {detail.paper_status === "Pending HOD Approval" ? (
                  <div
                    style={{
                      borderTop: "2px solid #e2e8f0",
                      paddingTop: 12,
                      marginBottom: 14,
                    }}
                  >
                    <label style={{ fontWeight: 700, display: "block", marginBottom: 6 }}>
                      HOD Comments / Feedback (required for Reject or Return)
                    </label>
                    <textarea
                      className="form-control"
                      rows={3}
                      value={comment}
                      onChange={(e) => setComment(e.target.value)}
                      placeholder="Enter approval remarks, rejection reason, or required corrections..."
                    />
                    <div
                      style={{
                        display: "flex",
                        gap: 8,
                        marginTop: 10,
                        flexWrap: "wrap",
                      }}
                    >
                      <button
                        type="button"
                        className="btn btn-primary"
                        disabled={submitting}
                        onClick={() => handleDecision("Approved")}
                      >
                        Approve Paper
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        disabled={submitting}
                        onClick={() => handleDecision("Returned for Correction")}
                      >
                        Return for Correction
                      </button>
                      <button
                        type="button"
                        className="btn btn-danger"
                        disabled={submitting}
                        onClick={() => handleDecision("Rejected")}
                      >
                        Reject Paper
                      </button>
                    </div>
                  </div>
                ) : (
                  detail.hod_comment && (
                    <div className="alert alert-info" style={{ marginBottom: 14 }}>
                      <strong>Latest HOD Feedback ({detail.paper_status}):</strong>{" "}
                      {detail.hod_comment}
                    </div>
                  )
                )}

                {/* Approval History */}
                {detail.approval_history?.length > 0 && (
                  <div
                    style={{
                      borderTop: "1px solid #e2e8f0",
                      paddingTop: 10,
                    }}
                  >
                    <strong style={{ fontSize: 13 }}>Approval History</strong>
                    <ul style={{ margin: "6px 0 0", paddingLeft: 18, fontSize: 12.5 }}>
                      {detail.approval_history.map((h) => (
                        <li key={h.id} style={{ marginBottom: 4 }}>
                          <strong>{h.decision}</strong> by {h.actor_name} (
                          {h.actor_role}) • {formatDateTime(h.created_at)}
                          {h.comment ? ` — ${h.comment}` : ""}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
