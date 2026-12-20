import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { formatDateTime } from "../../components/PaperDetailsModal";
import { useAuth } from "../../context/AuthContext";
import {
  downloadQuestionPaper,
  fetchQuestionBank,
  fetchQuestionBankFilters,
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

  const dupPath = user?.role === "HOD" ? "/hod/duplicates" : "/teacher/duplicates";

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Approved Question Bank</h1>
          <p>
            Searchable repository containing <strong>only HOD-approved</strong>{" "}
            questions for{" "}
            <strong>{user?.school_name || "participating schools"}</strong>.
          </p>
        </div>
        <Link to={dupPath} className="btn btn-secondary">
          Duplicate Detection
        </Link>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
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
        <div className="question-cards-list">
          {questions.map((q) => (
            <article key={q.id} className="question-card">
              <div className="question-card-header">
                <div className="question-badges">
                  <span className="q-num-badge">{q.question_number}</span>
                  <span className="q-meta-pill">{q.class_name}</span>
                  <span className="q-meta-pill">{q.subject}</span>
                  <span className="q-meta-pill">{q.marks} Marks</span>
                  <span className="q-meta-pill">{q.question_type}</span>
                  {q.ai_difficulty && (
                    <span className="q-meta-pill">{q.ai_difficulty}</span>
                  )}
                  <span className="q-meta-pill">{q.academic_year}</span>
                </div>
                <span className="status-badge status-approved">Approved</span>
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
                  <div className="math-expr-title">Mathematical Expressions</div>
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
                  gap: 10,
                  marginTop: 12,
                  paddingTop: 10,
                  borderTop: "1px solid var(--border-color)",
                  fontSize: 12.5,
                  color: "var(--text-secondary)",
                }}
              >
                <div>
                  <strong>Source Paper:</strong> {q.paper_name} (Paper #
                  {q.paper_id}
                  {q.page_number ? `, Page ${q.page_number}` : ""}) •{" "}
                  {q.school_name}
                  {(q.ai_suggested_chapter || q.ai_suggested_topic) && (
                    <>
                      {" "}
                      • <strong>Chapter/Topic:</strong>{" "}
                      {q.ai_suggested_chapter || "-"} /{" "}
                      {q.ai_suggested_topic || "-"}
                    </>
                  )}
                  <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                    Approved by {q.reviewed_by_name || "HOD"} on{" "}
                    {formatDateTime(q.reviewed_at)}
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => handleDownloadSource(q)}
                >
                  Download Source Paper
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
