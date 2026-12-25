import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import OriginalPageViewer from "../../components/OriginalPageViewer";
import {
  editQuestion,
  fetchPapers,
  fetchQuestions,
  mergeQuestions,
  reorderPaperQuestions,
  splitQuestion,
  teacherVerifyClearQuestions,
  teacherVerifyQuestion,
} from "../../services/api";

const QUESTION_TYPES = [
  "MCQ",
  "Very Short Answer",
  "Short Answer",
  "Numerical / Problem",
  "Long Answer",
];
const DIFFICULTIES = ["Easy", "Medium", "Hard"];

function getStatusBadgeClass(status) {
  if (status === "Approved") return "status-approved";
  if (status === "Rejected") return "status-rejected";
  return "status-review";
}

function getStatusLabel(status) {
  if (status === "Approved") return "Verified (Teacher)";
  if (status === "Rejected") return "Rejected (Teacher)";
  return "Pending Verification";
}

export default function ReviewExtractedQuestionsPage() {
  const [papers, setPapers] = useState([]);
  const [selectedPaperId, setSelectedPaperId] = useState("");
  const [questions, setQuestions] = useState([]);
  const [filterTab, setFilterTab] = useState("All");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [activePage, setActivePage] = useState(1);
  const [editingId, setEditingId] = useState(null);
  const [editForm, setEditForm] = useState({});
  const [splittingQuestion, setSplittingQuestion] = useState(null);
  const [splitForm, setSplitForm] = useState({});
  const [busyId, setBusyId] = useState(null);
  const [verifyingClear, setVerifyingClear] = useState(false);

  const selectedPaper = papers.find((p) => String(p.id) === String(selectedPaperId));

  useEffect(() => {
    let active = true;
    async function loadPapers() {
      try {
        const res = await fetchPapers();
        if (!active) return;
        const list = res.items || [];
        setPapers(list);
        const withQuestions = list.find((p) => p.extracted_question_count > 0);
        if (withQuestions) {
          setSelectedPaperId(String(withQuestions.id));
        } else if (list[0]) {
          setSelectedPaperId(String(list[0].id));
        }
      } catch (err) {
        if (active) setError(err.message || "Failed to load school papers.");
      }
    }
    loadPapers();
    return () => {
      active = false;
    };
  }, []);

  const loadQuestions = useCallback(async () => {
    if (!selectedPaperId) {
      setQuestions([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const data = await fetchQuestions({ paper_id: selectedPaperId });
      setQuestions(data || []);
      if (data && data.length > 0 && data[0].page_number) {
        setActivePage(data[0].page_number);
      } else {
        setActivePage(1);
      }
    } catch (err) {
      setError(err.message || "Failed to load extracted questions.");
    } finally {
      setLoading(false);
    }
  }, [selectedPaperId]);

  useEffect(() => {
    loadQuestions();
  }, [loadQuestions]);

  function startEdit(q) {
    setError("");
    setSuccess("");
    setSplittingQuestion(null);
    if (q.page_number) setActivePage(q.page_number);
    setEditingId(q.id);
    setEditForm({
      question_number: q.question_number,
      question_text: q.question_text,
      marks: q.marks,
      question_type: q.question_type,
      section_name: q.section_name || "",
      page_number: q.page_number || 1,
      or_alternative_text: q.or_alternative_text || "",
      ai_suggested_chapter: q.ai_suggested_chapter || "",
      ai_suggested_topic: q.ai_suggested_topic || "",
      ai_difficulty: q.ai_difficulty || "",
      teacher_notes: q.teacher_notes || "",
    });
  }

  async function handleSaveCorrections(questionId) {
    setError("");
    setSuccess("");
    if (!editForm.question_text || editForm.question_text.trim().length < 3) {
      setError("Question text must be at least 3 characters.");
      return;
    }

    setBusyId(questionId);
    try {
      const updated = await editQuestion(questionId, {
        question_number: editForm.question_number.trim(),
        question_text: editForm.question_text.trim(),
        marks: Number(editForm.marks) || 1,
        question_type: editForm.question_type,
        section_name: editForm.section_name.trim(),
        page_number: Number(editForm.page_number) || 1,
        has_or_alternative: Boolean(editForm.or_alternative_text.trim()),
        or_alternative_text: editForm.or_alternative_text.trim(),
        ai_suggested_chapter: editForm.ai_suggested_chapter.trim(),
        ai_suggested_topic: editForm.ai_suggested_topic.trim(),
        ai_difficulty: editForm.ai_difficulty,
        teacher_notes: editForm.teacher_notes.trim(),
      });
      setQuestions((prev) =>
        prev.map((q) => (q.id === updated.id ? updated : q))
      );
      setEditingId(null);
      setSuccess(
        `Saved corrections for ${updated.question_number}. Compare with the original image and click "Verify & Accept" when accurate.`
      );
    } catch (err) {
      setError(err.message || "Failed to save corrections.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleTeacherVerify(q, decision) {
    setError("");
    setSuccess("");
    let note = "";
    if (decision === "Rejected") {
      const entered = window.prompt(
        `Optional reason for rejecting digitised question ${q.question_number}:`,
        ""
      );
      if (entered === null) return;
      note = entered.trim();
    }
    setBusyId(q.id);
    try {
      const updated = await teacherVerifyQuestion(q.id, { decision, note });
      setQuestions((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item))
      );
      setSuccess(
        decision === "Approved"
          ? `Digitised question ${updated.question_number} verified and accepted by Teacher.`
          : `Digitised question ${updated.question_number} rejected by Teacher.`
      );
    } catch (err) {
      setError(err.message || "Failed to verify digitised question.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleVerifyAllClear() {
    if (!selectedPaperId) return;
    setError("");
    setSuccess("");
    setVerifyingClear(true);
    try {
      const res = await teacherVerifyClearQuestions(selectedPaperId);
      setSuccess(
        `Verified ${res.verified_count} clear digitised question(s). Please manually verify any remaining doubtful questions against the original image.`
      );
      await loadQuestions();
    } catch (err) {
      setError(err.message || "Failed to verify clear questions.");
    } finally {
      setVerifyingClear(false);
    }
  }

  function openSplit(q) {
    setEditingId(null);
    setError("");
    setSuccess("");
    const mid = Math.ceil(q.question_text.length / 2);
    const splitAt = q.question_text.indexOf(" ", mid);
    const cut = splitAt > 0 ? splitAt : mid;
    setSplittingQuestion(q);
    setSplitForm({
      first_question_number: `${q.question_number}a`,
      first_text: q.question_text.slice(0, cut).trim(),
      first_marks: Math.max(1, Math.floor(q.marks / 2) || 1),
      second_question_number: `${q.question_number}b`,
      second_text: q.question_text.slice(cut).trim(),
      second_marks: Math.max(1, Math.ceil(q.marks / 2) || 1),
    });
  }

  async function handleConfirmSplit(e) {
    e.preventDefault();
    if (!splittingQuestion) return;
    setError("");
    setSuccess("");
    setBusyId(splittingQuestion.id);
    try {
      await splitQuestion(splittingQuestion.id, {
        first_question_number: splitForm.first_question_number.trim(),
        first_text: splitForm.first_text.trim(),
        first_marks: Number(splitForm.first_marks) || 1,
        second_question_number: splitForm.second_question_number.trim(),
        second_text: splitForm.second_text.trim(),
        second_marks: Number(splitForm.second_marks) || 1,
      });
      setSplittingQuestion(null);
      setSuccess("Question split into two separate items successfully.");
      await loadQuestions();
    } catch (err) {
      setError(err.message || "Failed to split question.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleMergeWithNext(index) {
    const current = questions[index];
    const next = questions[index + 1];
    if (!current || !next) return;
    setError("");
    setSuccess("");
    setBusyId(current.id);
    try {
      await mergeQuestions({
        primary_question_id: current.id,
        secondary_question_id: next.id,
      });
      setSuccess(
        `Merged ${next.question_number} into ${current.question_number}.`
      );
      await loadQuestions();
    } catch (err) {
      setError(err.message || "Failed to merge questions.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleMove(index, direction) {
    const targetIdx = index + direction;
    if (targetIdx < 0 || targetIdx >= questions.length) return;
    const reordered = [...questions];
    const [moved] = reordered.splice(index, 1);
    reordered.splice(targetIdx, 0, moved);
    setQuestions(reordered);

    setError("");
    setSuccess("");
    try {
      const updated = await reorderPaperQuestions(
        selectedPaperId,
        reordered.map((q) => q.id)
      );
      setQuestions(updated);
      setSuccess("Question order updated.");
    } catch (err) {
      setError(err.message || "Failed to reorder questions.");
      await loadQuestions();
    }
  }

  const doubtfulCount = questions.filter(
    (q) => q.verification_flag === "Doubtful" && q.status === "Pending Review"
  ).length;
  const clearPendingCount = questions.filter(
    (q) => (q.verification_flag || "Clear") === "Clear" && q.status === "Pending Review"
  ).length;
  const verifiedCount = questions.filter((q) => q.status === "Approved").length;
  const rejectedCount = questions.filter((q) => q.status === "Rejected").length;

  const displayedQuestions = questions.filter((q) => {
    if (filterTab === "Doubtful") {
      return q.verification_flag === "Doubtful" && q.status === "Pending Review";
    }
    if (filterTab === "Clear") {
      return (q.verification_flag || "Clear") === "Clear" && q.status === "Pending Review";
    }
    if (filterTab === "Verified") return q.status === "Approved";
    if (filterTab === "Rejected") return q.status === "Rejected";
    return true;
  });

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Verify Digitised Questions (Teacher Only)</h1>
          <p>
            Compare OCR-extracted questions against the original uploaded image/PDF.
            Focus on <strong>doubtful</strong> questions, edit corrections, and accept
            or reject them directly. <strong>Digitised questions are NOT sent to the HOD.</strong>
          </p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <Link to="/teacher/duplicates" className="btn btn-secondary">
            Check Duplicates
          </Link>
          <button
            type="button"
            className="btn btn-primary"
            disabled={verifyingClear || clearPendingCount === 0}
            onClick={handleVerifyAllClear}
          >
            {verifyingClear
              ? "Verifying..."
              : `Verify All Clear (${clearPendingCount})`}
          </button>
        </div>
      </div>

      <div className="builder-step-tabs" role="tablist" style={{ marginBottom: 14 }}>
        {[
          { key: "All", label: `All (${questions.length})` },
          { key: "Doubtful", label: `Doubtful — Needs Check (${doubtfulCount})` },
          { key: "Clear", label: `Clear Pending (${clearPendingCount})` },
          { key: "Verified", label: `Verified (${verifiedCount})` },
          { key: "Rejected", label: `Rejected (${rejectedCount})` },
        ].map((tab) => (
          <button
            key={tab.key}
            type="button"
            className={`step-tab ${filterTab === tab.key ? "active" : ""}`}
            onClick={() => setFilterTab(tab.key)}
          >
            {tab.label}
          </button>
        ))}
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

      <div className="card" style={{ marginBottom: 18 }}>
        <div
          className="card-body"
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            flexWrap: "wrap",
          }}
        >
          <label
            htmlFor="review-paper-select"
            style={{ fontWeight: 600, whiteSpace: "nowrap" }}
          >
            Select Question Paper:
          </label>
          <select
            id="review-paper-select"
            className="form-control"
            style={{ flex: 1, minWidth: 260 }}
            value={selectedPaperId}
            onChange={(e) => {
              setEditingId(null);
              setSplittingQuestion(null);
              setSelectedPaperId(e.target.value);
            }}
          >
            {papers.length === 0 && (
              <option value="">No uploaded papers found</option>
            )}
            {papers.map((p) => (
              <option key={p.id} value={String(p.id)}>
                #{p.id} — {p.original_filename} ({p.class_name} {p.subject} •{" "}
                {p.extracted_question_count || 0} Qs)
              </option>
            ))}
          </select>
          {selectedPaper && (
            <Link
              to={`/teacher/extractions/${selectedPaper.id}`}
              className="btn btn-secondary btn-sm"
            >
              OCR Summary
            </Link>
          )}
        </div>
      </div>

      <div className="review-split-layout">
        <OriginalPageViewer
          paperId={selectedPaper?.id}
          paperName={selectedPaper?.original_filename}
          pageNumber={activePage}
          totalPages={selectedPaper?.page_count || 1}
          onPageChange={setActivePage}
        />

        <div>
          {loading ? (
            <div className="card">
              <div className="empty-state">
                <div className="spinner" style={{ margin: "0 auto 10px" }} />
                <p>Loading extracted questions...</p>
              </div>
            </div>
          ) : questions.length === 0 ? (
            <div className="card">
              <div className="empty-state">
                <h3>No extracted questions for this paper</h3>
                <p>
                  Run OCR extraction from Extraction Results first, or select a
                  paper that has extracted questions.
                </p>
                <Link to="/teacher/extractions" className="btn btn-primary">
                  Open Extraction Results
                </Link>
              </div>
            </div>
          ) : (
            <div className="question-cards-list">
              {displayedQuestions.map((q) => {
                const index = questions.findIndex((item) => item.id === q.id);
                const isLocked = false;
                const isDoubtful = q.verification_flag === "Doubtful";
                const isEditing = editingId === q.id;
                return (
                  <article
                    key={q.id}
                    className="question-card"
                    style={
                      isDoubtful && q.status === "Pending Review"
                        ? { borderColor: "#f59e0b", background: "#fffbeb" }
                        : undefined
                    }
                    onClick={() => {
                      if (q.page_number && q.page_number !== activePage) {
                        setActivePage(q.page_number);
                      }
                    }}
                  >
                    <div className="question-card-header">
                      <div className="question-badges">
                        <span className="q-num-badge">{q.question_number}</span>
                        <span className="q-meta-pill">Order #{q.order_index}</span>
                        {q.page_number && (
                          <span className="q-meta-pill">Page {q.page_number}</span>
                        )}
                        <span className="q-meta-pill">{q.marks} Marks</span>
                        <span className="q-meta-pill">{q.question_type}</span>
                        {isDoubtful && q.status === "Pending Review" && (
                          <span className="status-badge status-processing">
                            Doubtful OCR — Verify
                          </span>
                        )}
                        {!isDoubtful && q.status === "Pending Review" && (
                          <span className="status-badge status-approved">
                            Clear OCR
                          </span>
                        )}
                      </div>
                      <span
                        className={`status-badge ${getStatusBadgeClass(q.status)}`}
                      >
                        {getStatusLabel(q.status)}
                      </span>
                    </div>

                    {isDoubtful && q.doubtful_reasons?.length > 0 && q.status === "Pending Review" && (
                      <div
                        className="alert alert-info"
                        style={{ padding: "8px 12px", marginBottom: 10, fontSize: 12.5 }}
                      >
                        <strong>Why flagged as doubtful:</strong>{" "}
                        {q.doubtful_reasons.join(" • ")}
                      </div>
                    )}

                    {isEditing ? (
                      <div style={{ display: "grid", gap: 10 }}>
                        <div className="form-grid">
                          <div>
                            <label style={{ fontSize: 12, fontWeight: 600 }}>
                              Question Number
                            </label>
                            <input
                              type="text"
                              className="form-control"
                              value={editForm.question_number}
                              onChange={(e) =>
                                setEditForm({
                                  ...editForm,
                                  question_number: e.target.value,
                                })
                              }
                            />
                          </div>
                          <div style={{ display: "flex", gap: 8 }}>
                            <div style={{ flex: 1 }}>
                              <label style={{ fontSize: 12, fontWeight: 600 }}>
                                Marks
                              </label>
                              <input
                                type="number"
                                min={1}
                                max={50}
                                className="form-control"
                                value={editForm.marks}
                                onChange={(e) =>
                                  setEditForm({
                                    ...editForm,
                                    marks: e.target.value,
                                  })
                                }
                              />
                            </div>
                            <div style={{ flex: 1 }}>
                              <label style={{ fontSize: 12, fontWeight: 600 }}>
                                Page
                              </label>
                              <input
                                type="number"
                                min={1}
                                className="form-control"
                                value={editForm.page_number}
                                onChange={(e) =>
                                  setEditForm({
                                    ...editForm,
                                    page_number: e.target.value,
                                  })
                                }
                              />
                            </div>
                          </div>
                        </div>

                        <div>
                          <label style={{ fontSize: 12, fontWeight: 600 }}>
                            Question Text
                          </label>
                          <textarea
                            className="form-control"
                            rows={3}
                            value={editForm.question_text}
                            onChange={(e) =>
                              setEditForm({
                                ...editForm,
                                question_text: e.target.value,
                              })
                            }
                          />
                        </div>

                        <div className="form-grid">
                          <div>
                            <label style={{ fontSize: 12, fontWeight: 600 }}>
                              Question Type
                            </label>
                            <select
                              className="form-control"
                              value={editForm.question_type}
                              onChange={(e) =>
                                setEditForm({
                                  ...editForm,
                                  question_type: e.target.value,
                                })
                              }
                            >
                              {QUESTION_TYPES.map((t) => (
                                <option key={t} value={t}>
                                  {t}
                                </option>
                              ))}
                            </select>
                          </div>
                          <div>
                            <label style={{ fontSize: 12, fontWeight: 600 }}>
                              Difficulty
                            </label>
                            <select
                              className="form-control"
                              value={editForm.ai_difficulty}
                              onChange={(e) =>
                                setEditForm({
                                  ...editForm,
                                  ai_difficulty: e.target.value,
                                })
                              }
                            >
                              <option value="">Unspecified</option>
                              {DIFFICULTIES.map((d) => (
                                <option key={d} value={d}>
                                  {d}
                                </option>
                              ))}
                            </select>
                          </div>
                          <div>
                            <label style={{ fontSize: 12, fontWeight: 600 }}>
                              Chapter
                            </label>
                            <input
                              type="text"
                              className="form-control"
                              placeholder="e.g. Algebra"
                              value={editForm.ai_suggested_chapter}
                              onChange={(e) =>
                                setEditForm({
                                  ...editForm,
                                  ai_suggested_chapter: e.target.value,
                                })
                              }
                            />
                          </div>
                          <div>
                            <label style={{ fontSize: 12, fontWeight: 600 }}>
                              Topic
                            </label>
                            <input
                              type="text"
                              className="form-control"
                              placeholder="e.g. Quadratic Equations"
                              value={editForm.ai_suggested_topic}
                              onChange={(e) =>
                                setEditForm({
                                  ...editForm,
                                  ai_suggested_topic: e.target.value,
                                })
                              }
                            />
                          </div>
                        </div>

                        <div>
                          <label style={{ fontSize: 12, fontWeight: 600 }}>
                            OR Alternative (optional)
                          </label>
                          <input
                            type="text"
                            className="form-control"
                            value={editForm.or_alternative_text}
                            onChange={(e) =>
                              setEditForm({
                                ...editForm,
                                or_alternative_text: e.target.value,
                              })
                            }
                          />
                        </div>

                        <div>
                          <label style={{ fontSize: 12, fontWeight: 600 }}>
                            Teacher Notes (optional)
                          </label>
                          <input
                            type="text"
                            className="form-control"
                            value={editForm.teacher_notes}
                            onChange={(e) =>
                              setEditForm({
                                ...editForm,
                                teacher_notes: e.target.value,
                              })
                            }
                          />
                        </div>

                        <div className="table-actions">
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            disabled={busyId === q.id}
                            onClick={() => handleSaveCorrections(q.id)}
                          >
                            {busyId === q.id ? "Saving..." : "Save Corrections"}
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => setEditingId(null)}
                          >
                            Cancel
                          </button>
                        </div>
                      </div>
                    ) : (
                      <>
                        <p className="question-body-text">{q.question_text}</p>

                        {q.options?.length > 0 && (
                          <div className="mcq-options-grid">
                            {q.options.map((opt, i) => (
                              <div key={i} className="mcq-option-item">
                                <strong>{opt.label}</strong> {opt.text}
                              </div>
                            ))}
                          </div>
                        )}

                        {q.subquestions?.length > 0 && (
                          <div className="subquestions-list">
                            {q.subquestions.map((sub, i) => (
                              <div key={i}>
                                <strong>{sub.label}</strong> {sub.text}
                              </div>
                            ))}
                          </div>
                        )}

                        {q.has_or_alternative && q.or_alternative_text && (
                          <div className="or-alternative-box">
                            <span className="or-divider-label">OR</span>
                            <div>{q.or_alternative_text}</div>
                          </div>
                        )}

                        {(q.ai_suggested_chapter ||
                          q.ai_suggested_topic ||
                          q.ai_difficulty) && (
                          <div
                            style={{
                              fontSize: 12.5,
                              color: "var(--text-secondary)",
                              marginBottom: 8,
                            }}
                          >
                            <strong>Tags:</strong>{" "}
                            {q.ai_suggested_chapter || "-"} /{" "}
                            {q.ai_suggested_topic || "-"}{" "}
                            {q.ai_difficulty ? `(${q.ai_difficulty})` : ""}
                          </div>
                        )}

                        {q.teacher_verification_note && (
                          <div
                            className={`alert ${
                              q.status === "Rejected"
                                ? "alert-error"
                                : "alert-success"
                            }`}
                            style={{ padding: "8px 12px", marginBottom: 10 }}
                          >
                            <strong>Teacher Verification Note:</strong>{" "}
                            {q.teacher_verification_note}
                          </div>
                        )}

                        <div
                          className="table-actions"
                          style={{ flexWrap: "wrap", marginTop: 8 }}
                        >
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            disabled={index === 0 || busyId === q.id}
                            onClick={(e) => {
                              e.stopPropagation();
                              handleMove(index, -1);
                            }}
                          >
                            Move Up
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            disabled={
                              index === questions.length - 1 || busyId === q.id
                            }
                            onClick={(e) => {
                              e.stopPropagation();
                              handleMove(index, 1);
                            }}
                          >
                            Move Down
                          </button>
                          {!isLocked && (
                            <>
                              <button
                                type="button"
                                className="btn btn-secondary btn-sm"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  startEdit(q);
                                }}
                              >
                                Edit
                              </button>
                              <button
                                type="button"
                                className="btn btn-secondary btn-sm"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  openSplit(q);
                                }}
                              >
                                Split
                              </button>
                              {index < questions.length - 1 &&
                                questions[index + 1].status !== "Approved" && (
                                  <button
                                    type="button"
                                    className="btn btn-secondary btn-sm"
                                    disabled={busyId === q.id}
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      handleMergeWithNext(index);
                                    }}
                                  >
                                    Merge w/ Next
                                  </button>
                                )}
                              {q.status !== "Approved" && (
                                <button
                                  type="button"
                                  className="btn btn-primary btn-sm"
                                  disabled={busyId === q.id}
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    handleTeacherVerify(q, "Approved");
                                  }}
                                >
                                  Verify &amp; Accept
                                </button>
                              )}
                              {q.status !== "Rejected" && (
                                <button
                                  type="button"
                                  className="btn btn-danger-outline btn-sm"
                                  disabled={busyId === q.id}
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    handleTeacherVerify(q, "Rejected");
                                  }}
                                >
                                  Reject
                                </button>
                              )}
                            </>
                          )}
                        </div>
                      </>
                    )}
                  </article>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {splittingQuestion && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-panel">
            <div className="modal-header">
              <h3>Split Question {splittingQuestion.question_number}</h3>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setSplittingQuestion(null)}
              >
                Close
              </button>
            </div>
            <form onSubmit={handleConfirmSplit}>
              <div className="modal-body" style={{ display: "grid", gap: 12 }}>
                <div className="form-grid">
                  <div>
                    <label>First Q.No</label>
                    <input
                      type="text"
                      className="form-control"
                      value={splitForm.first_question_number}
                      onChange={(e) =>
                        setSplitForm({
                          ...splitForm,
                          first_question_number: e.target.value,
                        })
                      }
                    />
                  </div>
                  <div>
                    <label>First Marks</label>
                    <input
                      type="number"
                      min={1}
                      max={50}
                      className="form-control"
                      value={splitForm.first_marks}
                      onChange={(e) =>
                        setSplitForm({
                          ...splitForm,
                          first_marks: e.target.value,
                        })
                      }
                    />
                  </div>
                </div>
                <textarea
                  className="form-control"
                  rows={2}
                  value={splitForm.first_text}
                  onChange={(e) =>
                    setSplitForm({ ...splitForm, first_text: e.target.value })
                  }
                />

                <div className="form-grid">
                  <div>
                    <label>Second Q.No</label>
                    <input
                      type="text"
                      className="form-control"
                      value={splitForm.second_question_number}
                      onChange={(e) =>
                        setSplitForm({
                          ...splitForm,
                          second_question_number: e.target.value,
                        })
                      }
                    />
                  </div>
                  <div>
                    <label>Second Marks</label>
                    <input
                      type="number"
                      min={1}
                      max={50}
                      className="form-control"
                      value={splitForm.second_marks}
                      onChange={(e) =>
                        setSplitForm({
                          ...splitForm,
                          second_marks: e.target.value,
                        })
                      }
                    />
                  </div>
                </div>
                <textarea
                  className="form-control"
                  rows={2}
                  value={splitForm.second_text}
                  onChange={(e) =>
                    setSplitForm({ ...splitForm, second_text: e.target.value })
                  }
                />
              </div>
              <div className="modal-footer">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setSplittingQuestion(null)}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Confirm Split
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
