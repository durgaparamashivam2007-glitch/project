import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { formatDateTime } from "../../components/PaperDetailsModal";
import { useAuth } from "../../context/AuthContext";
import {
  downloadQuestionPaper,
  fetchBankRemovalHistory,
  fetchQuestionBank,
  fetchQuestionBankFilters,
  removeQuestionFromBank,
} from "../../services/api";

const DEFAULT_CLASSES = ["Class 10", "Class 12"];
const DEFAULT_SUBJECTS = ["Mathematics", "Science", "Social Science", "English"];
const DEFAULT_DIFFICULTIES = ["Easy", "Medium", "Hard"];
const DEFAULT_TYPES = [
  "MCQ",
  "Very Short Answer",
  "Short Answer",
  "Numerical / Problem",
  "Long Answer",
];

export default function QuestionBankPage() {
  const { user } = useAuth();
  const [questions, setQuestions] = useState([]);
  const [filterOptions, setFilterOptions] = useState({
    classes: DEFAULT_CLASSES,
    subjects: DEFAULT_SUBJECTS,
    chapters: [],
    topics: [],
    marks_options: [],
    question_types: DEFAULT_TYPES,
    difficulties: DEFAULT_DIFFICULTIES,
    academic_years: ["2024-2025", "2025-2026", "2026-2027"],
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Soft-removal modal & audit history state (HOD / Platform Admin)
  const [removingQuestion, setRemovingQuestion] = useState(null);
  const [removalReason, setRemovalReason] = useState("");
  const [removingBusy, setRemovingBusy] = useState(false);
  const [showAudit, setShowAudit] = useState(false);
  const [auditLogs, setAuditLogs] = useState([]);
  const [auditLoading, setAuditLoading] = useState(false);
  // Collapsible state keyed strictly by unique source paper_id
  const [collapsedSourceIds, setCollapsedSourceIds] = useState({});

  const groupedSources = useMemo(() => {
    const map = new Map();
    for (const q of questions) {
      const sourceId = q.paper_id;
      if (!map.has(sourceId)) {
        map.set(sourceId, {
          paper_id: sourceId,
          paper_name: q.paper_name || `Source Paper #${sourceId}`,
          class_name: q.class_name || "-",
          group_name: q.group_name || null,
          subject: q.subject || "-",
          academic_year: q.academic_year || "-",
          school_name: q.school_name || "",
          questions: [],
        });
      }
      map.get(sourceId).questions.push(q);
    }
    return Array.from(map.values()).map((grp) => ({
      ...grp,
      questions: [...grp.questions].sort(
        (a, b) => (a.order_index || 0) - (b.order_index || 0) || a.id - b.id
      ),
    }));
  }, [questions]);

  function toggleSource(paperId) {
    setCollapsedSourceIds((prev) => ({
      ...prev,
      [paperId]: !prev[paperId],
    }));
  }

  function setAllCollapsed(collapsed) {
    const next = {};
    groupedSources.forEach((g) => {
      next[g.paper_id] = collapsed;
    });
    setCollapsedSourceIds(next);
  }

  const [search, setSearch] = useState("");
  const [classFilter, setClassFilter] = useState("");
  const [subjectFilter, setSubjectFilter] = useState("");
  const [chapterFilter, setChapterFilter] = useState("");
  const [topicFilter, setTopicFilter] = useState("");
  const [marksFilter, setMarksFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [difficultyFilter, setDifficultyFilter] = useState("");
  const [yearFilter, setYearFilter] = useState("");
  const [includeShared, setIncludeShared] = useState(false);

  useEffect(() => {
    fetchQuestionBankFilters(includeShared)
      .then((meta) => {
        setFilterOptions({
          classes: meta.classes?.length ? meta.classes : DEFAULT_CLASSES,
          subjects: meta.subjects?.length ? meta.subjects : DEFAULT_SUBJECTS,
          chapters: meta.chapters || [],
          topics: meta.topics || [],
          marks_options: meta.marks_options || [],
          question_types: meta.question_types?.length
            ? meta.question_types
            : DEFAULT_TYPES,
          difficulties: meta.difficulties?.length
            ? meta.difficulties
            : DEFAULT_DIFFICULTIES,
          academic_years: meta.academic_years?.length
            ? meta.academic_years
            : ["2024-2025", "2025-2026", "2026-2027"],
        });
      })
      .catch(() => {});
  }, [includeShared]);

  const loadBank = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await fetchQuestionBank({
        search: search.trim(),
        class_name: classFilter,
        subject: subjectFilter,
        chapter: chapterFilter,
        topic: topicFilter,
        marks: marksFilter,
        question_type: typeFilter,
        difficulty: difficultyFilter,
        academic_year: yearFilter,
        include_shared: includeShared,
      });
      setQuestions(data || []);
    } catch (err) {
      setError(err.message || "Failed to load approved question bank.");
    } finally {
      setLoading(false);
    }
  }, [
    search,
    classFilter,
    subjectFilter,
    chapterFilter,
    topicFilter,
    marksFilter,
    typeFilter,
    difficultyFilter,
    yearFilter,
    includeShared,
  ]);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadBank();
    }, 200);
    return () => clearTimeout(timer);
  }, [loadBank]);

  function handleReset() {
    setSearch("");
    setClassFilter("");
    setSubjectFilter("");
    setChapterFilter("");
    setTopicFilter("");
    setMarksFilter("");
    setTypeFilter("");
    setDifficultyFilter("");
    setYearFilter("");
    setIncludeShared(false);
  }

  async function handleDownloadSource(q) {
    try {
      await downloadQuestionPaper(q.paper_id, q.paper_name);
    } catch (err) {
      setError(err.message || "Unable to download source question paper.");
    }
  }

  const canRemove = user?.role === "HOD" || user?.role === "Platform Admin";

  async function loadAuditHistory() {
    setAuditLoading(true);
    try {
      const logs = await fetchBankRemovalHistory();
      setAuditLogs(logs || []);
    } catch {
      setAuditLogs([]);
    } finally {
      setAuditLoading(false);
    }
  }

  async function handleConfirmRemove(e) {
    e.preventDefault();
    if (!removingQuestion) return;
    setError("");
    setSuccess("");
    setRemovingBusy(true);
    try {
      const res = await removeQuestionFromBank(
        removingQuestion.id,
        removalReason.trim()
      );
      setSuccess(
        `${res.message} Historical record and existing generated papers remain preserved.`
      );
      setRemovingQuestion(null);
      setRemovalReason("");
      await loadBank();
      if (showAudit) {
        await loadAuditHistory();
      }
      fetchQuestionBankFilters(includeShared)
        .then((meta) => {
          setFilterOptions({
            classes: meta.classes?.length ? meta.classes : DEFAULT_CLASSES,
            subjects: meta.subjects?.length ? meta.subjects : DEFAULT_SUBJECTS,
            chapters: meta.chapters || [],
            topics: meta.topics || [],
            marks_options: meta.marks_options || [],
            question_types: meta.question_types?.length
              ? meta.question_types
              : DEFAULT_TYPES,
            difficulties: meta.difficulties?.length
              ? meta.difficulties
              : DEFAULT_DIFFICULTIES,
            academic_years: meta.academic_years?.length
              ? meta.academic_years
              : ["2024-2025", "2025-2026", "2026-2027"],
          });
        })
        .catch(() => {});
    } catch (err) {
      setError(err.message || "Failed to remove question from Question Bank.");
    } finally {
      setRemovingBusy(false);
    }
  }

  const dupPath = user?.role === "HOD" ? "/hod/duplicates" : "/teacher/duplicates";

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>
            Approved Question Bank ({questions.length} Qs •{" "}
            {groupedSources.length}{" "}
            {groupedSources.length === 1 ? "Source Paper" : "Source Papers"})
          </h1>
          <p>
            All accepted questions are grouped by their{" "}
            <strong>unique uploaded source document ID</strong> for{" "}
            <strong>{user?.school_name || "participating schools"}</strong>.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          {groupedSources.length > 0 && (
            <>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setAllCollapsed(false)}
              >
                Expand All
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setAllCollapsed(true)}
              >
                Collapse All
              </button>
            </>
          )}
          {(canRemove || user?.role === "School Admin") && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => {
                const next = !showAudit;
                setShowAudit(next);
                if (next) loadAuditHistory();
              }}
            >
              {showAudit ? "Hide Removal History" : "Removal Audit History"}
            </button>
          )}
          <Link to={dupPath} className="btn btn-secondary">
            Duplicate Detection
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

      {showAudit && (
        <div className="card" style={{ marginBottom: 18 }}>
          <div className="card-header">
            <h2>Question Bank Removal Audit History</h2>
          </div>
          {auditLoading ? (
            <div className="empty-state">
              <p>Loading audit history...</p>
            </div>
          ) : auditLogs.length === 0 ? (
            <div className="empty-state">
              <p>No questions have been removed from the Question Bank yet.</p>
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Q.ID</th>
                    <th>Question</th>
                    <th>Source Paper</th>
                    <th>Removed By</th>
                    <th>Date</th>
                    <th>Reason</th>
                  </tr>
                </thead>
                <tbody>
                  {auditLogs.map((log) => (
                    <tr key={log.id}>
                      <td>#{log.question_id} ({log.question_number})</td>
                      <td>{log.question_text_preview}</td>
                      <td>{log.paper_name}</td>
                      <td>{log.removed_by_name}</td>
                      <td>{formatDateTime(log.removed_at)}</td>
                      <td>{log.reason || "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      <div className="card" style={{ marginBottom: 18 }}>
        <div className="card-body">
          <div style={{ marginBottom: 12 }}>
            <input
              type="text"
              className="form-control"
              placeholder="Search by keyword (question text, chapter, topic, paper name)..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <div className="bank-filters-grid">
            <select
              className="form-control"
              value={classFilter}
              onChange={(e) => setClassFilter(e.target.value)}
              aria-label="Filter by class"
            >
              <option value="">All Classes</option>
              {filterOptions.classes.map((c) => (
                <option key={c} value={c}>
                  {c}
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
              {filterOptions.subjects.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>

            <select
              className="form-control"
              value={chapterFilter}
              onChange={(e) => setChapterFilter(e.target.value)}
              aria-label="Filter by chapter"
            >
              <option value="">All Chapters</option>
              {filterOptions.chapters.map((ch) => (
                <option key={ch} value={ch}>
                  {ch}
                </option>
              ))}
            </select>

            <select
              className="form-control"
              value={topicFilter}
              onChange={(e) => setTopicFilter(e.target.value)}
              aria-label="Filter by topic"
            >
              <option value="">All Topics</option>
              {filterOptions.topics.map((tp) => (
                <option key={tp} value={tp}>
                  {tp}
                </option>
              ))}
            </select>

            <select
              className="form-control"
              value={marksFilter}
              onChange={(e) => setMarksFilter(e.target.value)}
              aria-label="Filter by marks"
            >
              <option value="">All Marks</option>
              {(filterOptions.marks_options.length
                ? filterOptions.marks_options
                : [1, 2, 3, 5, 10]
              ).map((m) => (
                <option key={m} value={String(m)}>
                  {m} Marks
                </option>
              ))}
            </select>

            <select
              className="form-control"
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              aria-label="Filter by question type"
            >
              <option value="">All Question Types</option>
              {filterOptions.question_types.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>

            <select
              className="form-control"
              value={difficultyFilter}
              onChange={(e) => setDifficultyFilter(e.target.value)}
              aria-label="Filter by difficulty"
            >
              <option value="">All Difficulties</option>
              {filterOptions.difficulties.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>

            <select
              className="form-control"
              value={yearFilter}
              onChange={(e) => setYearFilter(e.target.value)}
              aria-label="Filter by academic year"
            >
              <option value="">All Academic Years</option>
              {filterOptions.academic_years.map((yr) => (
                <option key={yr} value={yr}>
                  {yr}
                </option>
              ))}
            </select>
          </div>

          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              flexWrap: "wrap",
              gap: 10,
            }}
          >
            <label
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                fontSize: 13,
                color: "var(--text-secondary)",
              }}
            >
              <input
                type="checkbox"
                checked={includeShared}
                onChange={(e) => setIncludeShared(e.target.checked)}
              />
              Include opted-in shared schools
            </label>

            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={handleReset}
            >
              Reset All Filters
            </button>
          </div>
        </div>
      </div>

      {loading ? (
        <div className="card">
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 10px" }} />
            <p>Loading approved questions...</p>
          </div>
        </div>
      ) : questions.length === 0 ? (
        <div className="card">
          <div className="empty-state">
            <h3>No approved questions match your search</h3>
            <p>
              Only questions explicitly approved by the HOD appear in the
              Approved Question Bank.
            </p>
          </div>
        </div>
      ) : (
        <div style={{ display: "grid", gap: 16 }}>
          {groupedSources.map((source) => {
            const isCollapsed = Boolean(collapsedSourceIds[source.paper_id]);
            const pagesList = Array.from(
              new Set(
                source.questions
                  .map((q) => q.page_number)
                  .filter((p) => p !== null && p !== undefined)
              )
            ).sort((a, b) => a - b);

            return (
              <section
                key={`source-${source.paper_id}`}
                className="card"
                style={{ overflow: "hidden" }}
              >
                <div
                  className="card-header"
                  style={{
                    cursor: "pointer",
                    background: "#f8fafc",
                    flexWrap: "wrap",
                    gap: 10,
                  }}
                  onClick={() => toggleSource(source.paper_id)}
                >
                  <div style={{ flex: 1, minWidth: 260 }}>
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 8,
                        flexWrap: "wrap",
                      }}
                    >
                      <strong style={{ fontSize: 15 }}>
                        {isCollapsed ? "▸" : "▾"} {source.paper_name}
                      </strong>
                      <span className="q-num-badge">
                        Source ID #{source.paper_id}
                      </span>
                      <span className="status-badge status-approved">
                        {source.questions.length} Accepted{" "}
                        {source.questions.length === 1 ? "Question" : "Questions"}
                      </span>
                    </div>
                    <div
                      style={{
                        fontSize: 12.5,
                        color: "#475569",
                        marginTop: 4,
                      }}
                    >
                      <strong>Class:</strong> {source.class_name}
                      {source.group_name ? (
                        <>
                          {" "}
                          • <strong>Group:</strong> {source.group_name}
                        </>
                      ) : null}{" "}
                      • <strong>Subject:</strong> {source.subject} •{" "}
                      <strong>Academic Year:</strong> {source.academic_year}
                      {pagesList.length > 0 && (
                        <>
                          {" "}
                          • <strong>Pages:</strong> {pagesList.join(", ")}
                        </>
                      )}
                    </div>
                  </div>
                  <div
                    className="table-actions"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => toggleSource(source.paper_id)}
                    >
                      {isCollapsed ? "Expand" : "Collapse"}
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() =>
                        handleDownloadSource({
                          paper_id: source.paper_id,
                          paper_name: source.paper_name,
                        })
                      }
                    >
                      Download Source Paper
                    </button>
                  </div>
                </div>

                {!isCollapsed && (
                  <div
                    className="card-body"
                    style={{ display: "grid", gap: 12 }}
                  >
                    {source.questions.map((q) => (
                      <article
                        key={q.id}
                        style={{
                          border: "1px solid var(--border-color)",
                          borderRadius: 8,
                          padding: 12,
                          background: "#ffffff",
                        }}
                      >
                        <div className="question-card-header">
                          <div className="question-badges">
                            <span className="q-num-badge">
                              {q.question_number}
                            </span>
                            {q.page_number && (
                              <span className="q-meta-pill">
                                Page {q.page_number}
                              </span>
                            )}
                            <span className="q-meta-pill">{q.marks} Marks</span>
                            <span className="q-meta-pill">
                              {q.question_type}
                            </span>
                            {q.ai_difficulty && (
                              <span className="q-meta-pill">
                                {q.ai_difficulty}
                              </span>
                            )}
                          </div>
                          <span className="status-badge status-approved">
                            Accepted
                          </span>
                        </div>

                        <p className="question-body-text">{q.question_text}</p>

                        {q.options?.length > 0 && (
                          <div className="mcq-options-grid">
                            {q.options.map((opt, idx) => (
                              <div key={idx} className="mcq-option-item">
                                <strong>{opt.label}</strong> {opt.text}
                              </div>
                            ))}
                          </div>
                        )}

                        {q.subquestions?.length > 0 && (
                          <div className="subquestions-list">
                            {q.subquestions.map((sub, idx) => (
                              <div key={idx}>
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

                        {q.math_expressions?.length > 0 && (
                          <div className="math-expr-box">
                            <div className="math-expr-title">
                              Mathematical Expressions
                            </div>
                            <div className="math-expr-chips">
                              {q.math_expressions.map((expr, idx) => (
                                <code key={idx} className="math-chip">
                                  {expr}
                                </code>
                              ))}
                            </div>
                          </div>
                        )}

                        <div
                          style={{
                            display: "flex",
                            alignItems: "center",
                            justifyContent: "space-between",
                            flexWrap: "wrap",
                            gap: 8,
                            marginTop: 10,
                            paddingTop: 8,
                            borderTop: "1px solid var(--border-color)",
                            fontSize: 12,
                            color: "var(--text-secondary)",
                          }}
                        >
                          <div>
                            {(q.ai_suggested_chapter || q.ai_suggested_topic) && (
                              <span>
                                <strong>Chapter/Topic:</strong>{" "}
                                {q.ai_suggested_chapter || "-"} /{" "}
                                {q.ai_suggested_topic || "-"} •{" "}
                              </span>
                            )}
                            Verified by{" "}
                            {q.teacher_verified_by_name ||
                              q.reviewed_by_name ||
                              "Teacher"}{" "}
                            on{" "}
                            {formatDateTime(
                              q.teacher_verified_at || q.reviewed_at
                            )}
                          </div>
                          {canRemove && (
                            <button
                              type="button"
                              className="btn btn-danger-outline btn-sm"
                              onClick={() => {
                                setRemovalReason("");
                                setRemovingQuestion(q);
                              }}
                            >
                              Remove from Bank
                            </button>
                          )}
                        </div>
                      </article>
                    ))}
                  </div>
                )}
              </section>
            );
          })}
        </div>
      )}

      {removingQuestion && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-panel">
            <div className="modal-header">
              <h3>Remove Question {removingQuestion.question_number} from Bank</h3>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setRemovingQuestion(null)}
              >
                Close
              </button>
            </div>
            <form onSubmit={handleConfirmRemove}>
              <div className="modal-body" style={{ display: "grid", gap: 12 }}>
                <p style={{ margin: 0, fontSize: 13.5, color: "#334155" }}>
                  Are you sure you want to remove{" "}
                  <strong>{removingQuestion.question_number}</strong> (Q#
                  {removingQuestion.id}) from the active Approved Question Bank?
                </p>
                <div className="alert alert-info" style={{ margin: 0, fontSize: 12.5 }}>
                  This performs a <strong>safe archive (soft removal)</strong>.
                  The original digitised question, source document, and any
                  existing generated or approved examination papers remain
                  preserved unchanged.
                </div>
                <div className="form-group" style={{ marginBottom: 0 }}>
                  <label>Reason for removal (optional)</label>
                  <textarea
                    className="form-control"
                    rows={3}
                    placeholder="e.g. Outdated syllabus topic, duplicate wording, superseded..."
                    value={removalReason}
                    onChange={(e) => setRemovalReason(e.target.value)}
                  />
                </div>
              </div>
              <div className="modal-footer">
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={removingBusy}
                  onClick={() => setRemovingQuestion(null)}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-danger"
                  disabled={removingBusy}
                >
                  {removingBusy ? "Removing..." : "Confirm Remove"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
