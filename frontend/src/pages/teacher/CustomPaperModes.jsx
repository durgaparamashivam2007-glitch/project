import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  addCustomQuestion,
  createGeneratedPaper,
  deleteCustomQuestion,
  downloadGeneratedPaperExport,
  downloadGeneratedPaperImages,
  fetchAIStatus,
  fetchBlueprints,
  fetchGeneratedPaperHistory,
  fetchSyllabuses,
  finalizeGeneratedPaper,
  generateAIPaper,
  regenerateAllAIQuestions,
  regenerateCustomQuestion,
  reorderCustomQuestions,
  submitPaperToHod,
  updateCustomQuestion,
  updateGeneratedPaper,
} from "../../services/api";

const CLASSES = ["Class 10", "Class 12"];
const SUBJECTS = ["Mathematics", "Science", "Social Science", "English"];
const YEARS = ["2024-2025", "2025-2026", "2026-2027"];
const QTYPES = ["MCQ", "Very Short Answer", "Short Answer", "Long Answer"];
const DIFFS = ["Easy", "Medium", "Difficult"];
const DEFAULT_INST =
  "1. Read all questions carefully before answering.\n" +
  "2. Internal OR choices carry marks once; attempt only one option where OR is given.";

function calcSectionTotal(sections) {
  return sections.reduce(
    (sum, s) => sum + (Number(s.num_questions) || 0) * (Number(s.marks_per_question) || 0),
    0
  );
}

export function AISyllabusGeneratorPanel({ initialBlueprintId, onCreated }) {
  const [aiStatus, setAiStatus] = useState(null);
  const [syllabuses, setSyllabuses] = useState([]);
  const [blueprints, setBlueprints] = useState([]);
  const [selectedBlueprintId, setSelectedBlueprintId] = useState(
    initialBlueprintId || ""
  );
  const [syllabusId, setSyllabusId] = useState("");
  const [className, setClassName] = useState("Class 10");
  const [subject, setSubject] = useState("Mathematics");
  const [academicYear, setAcademicYear] = useState("2025-2026");
  const [examName, setExamName] = useState("Model Examination");
  const [duration, setDuration] = useState("3 Hours");
  const [maxMarks, setMaxMarks] = useState(100);
  const [instructions, setInstructions] = useState(DEFAULT_INST);
  const [sections, setSections] = useState([
    {
      section_name: "PART - I",
      question_type: "MCQ",
      num_questions: 10,
      marks_per_question: 1,
      allow_internal_or: false,
    },
    {
      section_name: "PART - II",
      question_type: "Short Answer",
      num_questions: 10,
      marks_per_question: 5,
      allow_internal_or: true,
    },
    {
      section_name: "PART - III",
      question_type: "Long Answer",
      num_questions: 4,
      marks_per_question: 10,
      allow_internal_or: true,
    },
  ]);
  const [difficulty, setDifficulty] = useState({ Easy: 30, Medium: 50, Difficult: 20 });
  const [unitWeightage, setUnitWeightage] = useState([]);
  const [chapterWeightage, setChapterWeightage] = useState([]);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([fetchAIStatus(), fetchSyllabuses(), fetchBlueprints()])
      .then(([status, syls, bps]) => {
        setAiStatus(status);
        setSyllabuses(syls);
        setBlueprints(bps);
        if (initialBlueprintId) {
          const bp = bps.find((b) => String(b.id) === String(initialBlueprintId));
          if (bp) applyBlueprint(bp);
        }
      })
      .catch((err) => setError(err.message || "Failed to load AI generation options."));
  }, [initialBlueprintId]);

  function applyBlueprint(bp) {
    setSelectedBlueprintId(String(bp.id));
    setClassName(bp.class_name);
    setSubject(bp.subject);
    setAcademicYear(bp.academic_year);
    setExamName(bp.exam_name);
    setDuration(bp.duration);
    setMaxMarks(Number(bp.max_marks) || 50);
    setInstructions(bp.instructions || DEFAULT_INST);
    if (bp.syllabus_id) setSyllabusId(String(bp.syllabus_id));
    if (bp.difficulty_distribution) setDifficulty(bp.difficulty_distribution);
    setUnitWeightage(bp.unit_weightage || []);
    setChapterWeightage(bp.chapter_weightage || []);
    if (bp.sections?.length) {
      setSections(
        bp.sections.map((s) => ({
          section_name: s.section_name,
          question_type: s.question_type,
          num_questions: s.num_questions,
          marks_per_question: s.marks_per_question,
          allow_internal_or: Boolean(s.allow_internal_or),
        }))
      );
    }
  }

  async function handleGenerate(e) {
    e.preventDefault();
    setError("");
    if (!syllabusId) {
      setError("Please select an uploaded syllabus first.");
      return;
    }
    const secTotal = calcSectionTotal(sections);
    if (!Number(maxMarks) || Number(maxMarks) <= 0) {
      setError("Maximum marks must be greater than 0.");
      return;
    }
    if (secTotal !== Number(maxMarks)) {
      setError(
        `Section total (${secTotal} marks) must equal Maximum Marks (${maxMarks}).`
      );
      return;
    }
    setGenerating(true);
    try {
      const created = await generateAIPaper({
        board_name: "Tamil Nadu State Board (Samacheer Kalvi)",
        class_name: className,
        medium: "English",
        subject,
        academic_year: academicYear,
        exam_name: examName.trim(),
        duration: duration.trim(),
        max_marks: Number(maxMarks),
        instructions,
        syllabus_id: Number(syllabusId),
        blueprint_id: selectedBlueprintId ? Number(selectedBlueprintId) : null,
        difficulty_distribution: difficulty,
        unit_weightage: unitWeightage,
        chapter_weightage: chapterWeightage,
        sections: sections.map((s) => ({
          ...s,
          num_questions: Number(s.num_questions),
          marks_per_question: Number(s.marks_per_question),
        })),
      });
      onCreated(created.id);
    } catch (err) {
      setError(err.message || "AI generation failed.");
    } finally {
      setGenerating(false);
    }
  }

  const secTotal = calcSectionTotal(sections);

  return (
    <div className="card" style={{ marginBottom: 20 }}>
      <div className="card-header">
        <h2>Option 2: Generate Using Uploaded Syllabus (AI)</h2>
      </div>
      <div className="card-body">
        {aiStatus && !aiStatus.configured && (
          <div className="alert alert-error" role="alert">
            <strong>AI Provider Not Configured:</strong> {aiStatus.message}
          </div>
        )}
        {aiStatus && aiStatus.configured && (
          <div className="alert alert-success">{aiStatus.message}</div>
        )}
        {error && <div className="alert alert-error">{error}</div>}

        <p style={{ fontSize: 13, color: "#475569" }}>
          AI-generated questions are grounded strictly in your selected uploaded syllabus
          and are practice/draft questions (never claimed as official Board questions).
          You can edit, regenerate, add, or remove questions before final export.
        </p>

        <form onSubmit={handleGenerate}>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
              gap: 12,
            }}
          >
            <div className="form-group">
              <label>Use Saved Blueprint (optional)</label>
              <select
                className="form-control"
                value={selectedBlueprintId}
                onChange={(e) => {
                  const bp = blueprints.find((b) => String(b.id) === e.target.value);
                  if (bp) applyBlueprint(bp);
                  else setSelectedBlueprintId("");
                }}
              >
                <option value="">-- Configure manually --</option>
                {blueprints.map((bp) => (
                  <option key={bp.id} value={bp.id}>
                    {bp.name} ({bp.max_marks}M)
                  </option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label>Uploaded Syllabus *</label>
              <select
                className="form-control"
                required
                value={syllabusId}
                onChange={(e) => setSyllabusId(e.target.value)}
              >
                <option value="">-- Select syllabus --</option>
                {syllabuses.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.title} ({s.unit_count} units)
                  </option>
                ))}
              </select>
              {syllabuses.length === 0 && (
                <div style={{ fontSize: 12, marginTop: 4 }}>
                  <Link to="/teacher/syllabus">Upload a syllabus first →</Link>
                </div>
              )}
            </div>
            <div className="form-group">
              <label>Class</label>
              <select
                className="form-control"
                value={className}
                onChange={(e) => setClassName(e.target.value)}
              >
                {CLASSES.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label>Subject</label>
              <select
                className="form-control"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
              >
                {SUBJECTS.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label>Academic Year</label>
              <select
                className="form-control"
                value={academicYear}
                onChange={(e) => setAcademicYear(e.target.value)}
              >
                {YEARS.map((y) => (
                  <option key={y}>{y}</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label>Examination Name</label>
              <input
                className="form-control"
                required
                value={examName}
                onChange={(e) => setExamName(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label>Duration</label>
              <input
                className="form-control"
                required
                value={duration}
                onChange={(e) => setDuration(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label>Maximum Marks (Custom)</label>
              <input
                type="number"
                min={1}
                className="form-control"
                value={maxMarks}
                onChange={(e) =>
                  setMaxMarks(Math.min(100, Math.max(1, Number(e.target.value) || 0)))
                }
              />
            </div>
          </div>

          <h3>Sections ({secTotal} / {maxMarks} marks)</h3>
          {sections.map((s, idx) => (
            <div
              key={idx}
              style={{
                display: "grid",
                gridTemplateColumns: "1.2fr 1.2fr 90px 90px 90px auto auto",
                gap: 8,
                alignItems: "center",
                marginBottom: 8,
              }}
            >
              <input
                className="form-control"
                value={s.section_name}
                onChange={(e) =>
                  setSections((prev) =>
                    prev.map((x, i) =>
                      i === idx ? { ...x, section_name: e.target.value } : x
                    )
                  )
                }
              />
              <select
                className="form-control"
                value={s.question_type}
                onChange={(e) =>
                  setSections((prev) =>
                    prev.map((x, i) =>
                      i === idx ? { ...x, question_type: e.target.value } : x
                    )
                  )
                }
              >
                {QTYPES.map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </select>
              <input
                type="number"
                min={1}
                className="form-control"
                value={s.num_questions}
                onChange={(e) =>
                  setSections((prev) =>
                    prev.map((x, i) =>
                      i === idx ? { ...x, num_questions: Number(e.target.value) } : x
                    )
                  )
                }
              />
              <input
                type="number"
                min={1}
                className="form-control"
                value={s.marks_per_question}
                onChange={(e) =>
                  setSections((prev) =>
                    prev.map((x, i) =>
                      i === idx ? { ...x, marks_per_question: Number(e.target.value) } : x
                    )
                  )
                }
              />
              <span style={{ fontSize: 13, fontWeight: 600 }}>
                = {(Number(s.num_questions) || 0) * (Number(s.marks_per_question) || 0)}M
              </span>
              <label style={{ fontSize: 12 }}>
                <input
                  type="checkbox"
                  checked={s.allow_internal_or}
                  onChange={(e) =>
                    setSections((prev) =>
                      prev.map((x, i) =>
                        i === idx ? { ...x, allow_internal_or: e.target.checked } : x
                      )
                    )
                  }
                />{" "}
                OR
              </label>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={sections.length <= 1}
                onClick={() =>
                  setSections((prev) => prev.filter((_, i) => i !== idx))
                }
              >
                ×
              </button>
            </div>
          ))}
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() =>
              setSections((prev) => [
                ...prev,
                {
                  section_name: `PART - ${prev.length + 1}`,
                  question_type: "Short Answer",
                  num_questions: 1,
                  marks_per_question: 5,
                  allow_internal_or: false,
                },
              ])
            }
          >
            + Add Section
          </button>

          <div style={{ marginTop: 16 }}>
            <button type="submit" className="btn btn-primary" disabled={generating}>
              {generating ? "Generating Questions via AI..." : "Generate Paper Using Syllabus (AI)"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function ManualPaperBuilderPanel({ initialBlueprintId, onCreated }) {
  const [blueprints, setBlueprints] = useState([]);
  const [selectedBlueprintId, setSelectedBlueprintId] = useState(
    initialBlueprintId || ""
  );
  const [className, setClassName] = useState("Class 10");
  const [subject, setSubject] = useState("Mathematics");
  const [academicYear, setAcademicYear] = useState("2025-2026");
  const [examName, setExamName] = useState("Unit Test");
  const [duration, setDuration] = useState("1.5 Hours");
  const [maxMarks, setMaxMarks] = useState(25);
  const [instructions, setInstructions] = useState(DEFAULT_INST);
  const [sections, setSections] = useState([
    {
      section_name: "PART - I",
      question_type: "Short Answer",
      num_questions: 2,
      marks_per_question: 5,
      allow_internal_or: true,
      custom_questions: [
        {
          question_text: "",
          or_alternative_text: "",
          marks: 5,
          question_type: "Short Answer",
          difficulty: "Medium",
        },
        {
          question_text: "",
          or_alternative_text: "",
          marks: 5,
          question_type: "Short Answer",
          difficulty: "Medium",
        },
      ],
    },
    {
      section_name: "PART - II",
      question_type: "Long Answer",
      num_questions: 1,
      marks_per_question: 15,
      allow_internal_or: false,
      custom_questions: [
        {
          question_text: "",
          or_alternative_text: "",
          marks: 15,
          question_type: "Long Answer",
          difficulty: "Difficult",
        },
      ],
    },
  ]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchBlueprints()
      .then((bps) => {
        setBlueprints(bps);
        if (initialBlueprintId) {
          const bp = bps.find((b) => String(b.id) === String(initialBlueprintId));
          if (bp) applyBlueprint(bp);
        }
      })
      .catch(() => {});
  }, [initialBlueprintId]);

  function applyBlueprint(bp) {
    setSelectedBlueprintId(String(bp.id));
    setClassName(bp.class_name);
    setSubject(bp.subject);
    setAcademicYear(bp.academic_year);
    setExamName(bp.exam_name);
    setDuration(bp.duration);
    setMaxMarks(Number(bp.max_marks) || 50);
    setInstructions(bp.instructions || DEFAULT_INST);
    setSections(
      (bp.sections || []).map((s) => ({
        section_name: s.section_name,
        question_type: s.question_type,
        num_questions: s.num_questions,
        marks_per_question: s.marks_per_question,
        allow_internal_or: Boolean(s.allow_internal_or),
        custom_questions: Array.from({ length: s.num_questions }, () => ({
          question_text: "",
          or_alternative_text: "",
          marks: s.marks_per_question,
          question_type: s.question_type,
          difficulty: "Medium",
        })),
      }))
    );
  }

  async function handleSave(e) {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      const payload = {
        board_name: "Tamil Nadu State Board (Samacheer Kalvi)",
        class_name: className,
        medium: "English",
        subject,
        academic_year: academicYear,
        exam_name: examName.trim(),
        duration: duration.trim(),
        max_marks: Number(maxMarks),
        instructions,
        generation_mode: "manual",
        blueprint_id: selectedBlueprintId ? Number(selectedBlueprintId) : null,
        sections: sections.map((s) => ({
          section_name: s.section_name.trim(),
          question_type: s.question_type,
          num_questions: Number(s.num_questions),
          marks_per_question: Number(s.marks_per_question),
          allow_internal_or: Boolean(s.allow_internal_or),
          allow_duplicates: false,
          custom_questions: s.custom_questions
            .filter((q) => q.question_text.trim())
            .map((q) => ({
              question_text: q.question_text.trim(),
              or_alternative_text: s.allow_internal_or
                ? q.or_alternative_text.trim() || null
                : null,
              marks: Number(q.marks) || Number(s.marks_per_question),
              question_type: q.question_type || s.question_type,
              difficulty: q.difficulty || "Medium",
            })),
        })),
      };
      const created = await createGeneratedPaper(payload);
      onCreated(created.id);
    } catch (err) {
      setError(err.message || "Failed to create manual question paper.");
    } finally {
      setSaving(false);
    }
  }

  const secTotal = calcSectionTotal(sections);

  return (
    <div className="card" style={{ marginBottom: 20 }}>
      <div className="card-header">
        <h2>Option 3: Manual Question Paper Creation</h2>
      </div>
      <div className="card-body">
        {error && <div className="alert alert-error">{error}</div>}
        <form onSubmit={handleSave}>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))",
              gap: 12,
            }}
          >
            <div className="form-group">
              <label>Use Saved Blueprint (optional)</label>
              <select
                className="form-control"
                value={selectedBlueprintId}
                onChange={(e) => {
                  const bp = blueprints.find((b) => String(b.id) === e.target.value);
                  if (bp) applyBlueprint(bp);
                  else setSelectedBlueprintId("");
                }}
              >
                <option value="">-- Configure manually --</option>
                {blueprints.map((bp) => (
                  <option key={bp.id} value={bp.id}>
                    {bp.name} ({bp.max_marks}M)
                  </option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label>Class</label>
              <select
                className="form-control"
                value={className}
                onChange={(e) => setClassName(e.target.value)}
              >
                {CLASSES.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label>Subject</label>
              <select
                className="form-control"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
              >
                {SUBJECTS.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label>Examination Name</label>
              <input
                className="form-control"
                required
                value={examName}
                onChange={(e) => setExamName(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label>Duration</label>
              <input
                className="form-control"
                required
                value={duration}
                onChange={(e) => setDuration(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label>Maximum Marks (Custom)</label>
              <input
                type="number"
                min={1}
                className="form-control"
                value={maxMarks}
                onChange={(e) =>
                  setMaxMarks(Math.min(100, Math.max(1, Number(e.target.value) || 0)))
                }
              />
            </div>
          </div>

          <h3>
            Sections &amp; Questions (Blueprint: {secTotal} / {maxMarks} marks)
          </h3>

          {sections.map((sec, sIdx) => (
            <div
              key={sIdx}
              style={{
                border: "1px solid #cbd5e1",
                borderRadius: 8,
                padding: 12,
                marginBottom: 14,
                background: "#f8fafc",
              }}
            >
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "1.2fr 1.2fr 90px 90px auto auto",
                  gap: 8,
                  alignItems: "center",
                  marginBottom: 10,
                }}
              >
                <input
                  className="form-control"
                  value={sec.section_name}
                  onChange={(e) =>
                    setSections((prev) =>
                      prev.map((x, i) =>
                        i === sIdx ? { ...x, section_name: e.target.value } : x
                      )
                    )
                  }
                />
                <select
                  className="form-control"
                  value={sec.question_type}
                  onChange={(e) =>
                    setSections((prev) =>
                      prev.map((x, i) =>
                        i === sIdx ? { ...x, question_type: e.target.value } : x
                      )
                    )
                  }
                >
                  {QTYPES.map((t) => (
                    <option key={t}>{t}</option>
                  ))}
                </select>
                <input
                  type="number"
                  min={1}
                  className="form-control"
                  title="Expected question count"
                  value={sec.num_questions}
                  onChange={(e) =>
                    setSections((prev) =>
                      prev.map((x, i) =>
                        i === sIdx ? { ...x, num_questions: Number(e.target.value) } : x
                      )
                    )
                  }
                />
                <input
                  type="number"
                  min={1}
                  className="form-control"
                  title="Marks per question"
                  value={sec.marks_per_question}
                  onChange={(e) =>
                    setSections((prev) =>
                      prev.map((x, i) =>
                        i === sIdx
                          ? { ...x, marks_per_question: Number(e.target.value) }
                          : x
                      )
                    )
                  }
                />
                <label style={{ fontSize: 12 }}>
                  <input
                    type="checkbox"
                    checked={sec.allow_internal_or}
                    onChange={(e) =>
                      setSections((prev) =>
                        prev.map((x, i) =>
                          i === sIdx ? { ...x, allow_internal_or: e.target.checked } : x
                        )
                      )
                    }
                  />{" "}
                  OR
                </label>
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={sections.length <= 1}
                  onClick={() =>
                    setSections((prev) => prev.filter((_, i) => i !== sIdx))
                  }
                >
                  Remove Section
                </button>
              </div>

              {sec.custom_questions.map((q, qIdx) => (
                <div
                  key={qIdx}
                  style={{
                    borderTop: "1px dashed #cbd5e1",
                    paddingTop: 10,
                    marginTop: 10,
                  }}
                >
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 90px 120px auto", gap: 8 }}>
                    <textarea
                      className="form-control"
                      rows={2}
                      placeholder={`Question ${qIdx + 1} text...`}
                      value={q.question_text}
                      onChange={(e) =>
                        setSections((prev) =>
                          prev.map((s, si) =>
                            si !== sIdx
                              ? s
                              : {
                                  ...s,
                                  custom_questions: s.custom_questions.map((item, qi) =>
                                    qi === qIdx
                                      ? { ...item, question_text: e.target.value }
                                      : item
                                  ),
                                }
                          )
                        )
                      }
                    />
                    <input
                      type="number"
                      min={1}
                      className="form-control"
                      value={q.marks}
                      onChange={(e) =>
                        setSections((prev) =>
                          prev.map((s, si) =>
                            si !== sIdx
                              ? s
                              : {
                                  ...s,
                                  custom_questions: s.custom_questions.map((item, qi) =>
                                    qi === qIdx
                                      ? { ...item, marks: Number(e.target.value) }
                                      : item
                                  ),
                                }
                          )
                        )
                      }
                    />
                    <select
                      className="form-control"
                      value={q.difficulty}
                      onChange={(e) =>
                        setSections((prev) =>
                          prev.map((s, si) =>
                            si !== sIdx
                              ? s
                              : {
                                  ...s,
                                  custom_questions: s.custom_questions.map((item, qi) =>
                                    qi === qIdx
                                      ? { ...item, difficulty: e.target.value }
                                      : item
                                  ),
                                }
                          )
                        )
                      }
                    >
                      {DIFFS.map((d) => (
                        <option key={d}>{d}</option>
                      ))}
                    </select>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() =>
                        setSections((prev) =>
                          prev.map((s, si) =>
                            si !== sIdx
                              ? s
                              : {
                                  ...s,
                                  custom_questions: s.custom_questions.filter(
                                    (_, qi) => qi !== qIdx
                                  ),
                                }
                          )
                        )
                      }
                    >
                      ×
                    </button>
                  </div>
                  {sec.allow_internal_or && (
                    <input
                      className="form-control"
                      style={{ marginTop: 6 }}
                      placeholder="Optional OR alternative question (counted once, not double-counted)"
                      value={q.or_alternative_text}
                      onChange={(e) =>
                        setSections((prev) =>
                          prev.map((s, si) =>
                            si !== sIdx
                              ? s
                              : {
                                  ...s,
                                  custom_questions: s.custom_questions.map((item, qi) =>
                                    qi === qIdx
                                      ? { ...item, or_alternative_text: e.target.value }
                                      : item
                                  ),
                                }
                          )
                        )
                      }
                    />
                  )}
                </div>
              ))}
              <button
                type="button"
                className="btn btn-secondary"
                style={{ marginTop: 8 }}
                onClick={() =>
                  setSections((prev) =>
                    prev.map((s, si) =>
                      si !== sIdx
                        ? s
                        : {
                            ...s,
                            custom_questions: [
                              ...s.custom_questions,
                              {
                                question_text: "",
                                or_alternative_text: "",
                                marks: s.marks_per_question,
                                question_type: s.question_type,
                                difficulty: "Medium",
                              },
                            ],
                          }
                    )
                  )
                }
              >
                + Add Question to {sec.section_name}
              </button>
            </div>
          ))}

          <div style={{ display: "flex", gap: 10 }}>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() =>
                setSections((prev) => [
                  ...prev,
                  {
                    section_name: `PART - ${prev.length + 1}`,
                    question_type: "Short Answer",
                    num_questions: 1,
                    marks_per_question: 5,
                    allow_internal_or: false,
                    custom_questions: [
                      {
                        question_text: "",
                        or_alternative_text: "",
                        marks: 5,
                        question_type: "Short Answer",
                        difficulty: "Medium",
                      },
                    ],
                  },
                ])
              }
            >
              + Add Section
            </button>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? "Saving Draft..." : "Save Draft & Preview Paper"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function CustomPaperPreviewEditor({ paper, onUpdated }) {
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busy, setBusy] = useState(false);
  const [history, setHistory] = useState([]);
  const [editingQ, setEditingQ] = useState(null);
  const [newQSectionId, setNewQSectionId] = useState(paper.sections?.[0]?.id || "");
  const [newQText, setNewQText] = useState("");
  const [newQOr, setNewQOr] = useState("");
  const [newQMarks, setNewQMarks] = useState(
    paper.sections?.[0]?.marks_per_question || 1
  );
  const [heading, setHeading] = useState(paper.paper_heading);
  const [schoolHeading, setSchoolHeading] = useState(paper.school_name_heading);
  const [inst, setInst] = useState(paper.instructions || DEFAULT_INST);

  useEffect(() => {
    fetchGeneratedPaperHistory(paper.id)
      .then((h) => setHistory(h))
      .catch(() => {});
  }, [paper.id, paper.updated_at]);

  async function saveMeta() {
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      const updated = await updateGeneratedPaper(paper.id, {
        paper_heading: heading,
        school_name_heading: schoolHeading,
        instructions: inst,
      });
      onUpdated(updated);
      setSuccess("Paper heading and instructions saved.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveEditQ() {
    if (!editingQ) return;
    setBusy(true);
    setError("");
    try {
      const updated = await updateCustomQuestion(paper.id, editingQ.id, {
        question_text: editingQ.question_text,
        or_alternative_text: editingQ.or_alternative_text || "",
        marks: Number(editingQ.marks),
        question_type: editingQ.question_type,
        difficulty: editingQ.difficulty,
      });
      setEditingQ(null);
      onUpdated(updated);
      setSuccess("Question updated and paper re-validated.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleAddManualQ(e) {
    e.preventDefault();
    if (!newQText.trim()) return;
    setBusy(true);
    setError("");
    try {
      const updated = await addCustomQuestion(paper.id, {
        section_id: Number(newQSectionId),
        question_text: newQText.trim(),
        or_alternative_text: newQOr.trim() || null,
        marks: Number(newQMarks),
      });
      setNewQText("");
      setNewQOr("");
      onUpdated(updated);
      setSuccess("Manual question added.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleDeleteQ(qid) {
    setBusy(true);
    setError("");
    try {
      const updated = await deleteCustomQuestion(paper.id, qid);
      onUpdated(updated);
      setSuccess("Question removed.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleMoveQ(section, idx, dir) {
    const allIds = paper.sections.flatMap((s) =>
      s.custom_questions.map((q) => q.id)
    );
    const secIds = section.custom_questions.map((q) => q.id);
    const target = idx + dir;
    if (target < 0 || target >= secIds.length) return;
    const a = allIds.indexOf(secIds[idx]);
    const b = allIds.indexOf(secIds[target]);
    [allIds[a], allIds[b]] = [allIds[b], allIds[a]];
    setBusy(true);
    try {
      const updated = await reorderCustomQuestions(paper.id, allIds);
      onUpdated(updated);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleRegenOne(qid) {
    setBusy(true);
    setError("");
    try {
      const updated = await regenerateCustomQuestion(paper.id, qid);
      onUpdated(updated);
      setSuccess("Question regenerated via AI.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleRegenAll() {
    if (!window.confirm("Regenerate all questions in this paper via AI?")) return;
    setBusy(true);
    setError("");
    try {
      const updated = await regenerateAllAIQuestions(paper.id);
      onUpdated(updated);
      setSuccess("All questions regenerated via AI.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveDraft() {
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      const updated = await finalizeGeneratedPaper(paper.id);
      onUpdated(updated);
      setSuccess("Validated draft saved. Review all questions and click 'Submit to HOD for Approval'.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmitToHod() {
    if (
      !window.confirm(
        `Submit "${paper.paper_heading}" to your HOD for approval?\n\nOnce submitted, editing will be locked unless the HOD returns it for correction.`
      )
    ) {
      return;
    }
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      const updated = await submitPaperToHod(paper.id);
      onUpdated(updated);
      setSuccess("Paper submitted to HOD for approval.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleExport(fmt) {
    setError("");
    try {
      if (fmt === "png" || fmt === "jpg") {
        await downloadGeneratedPaperImages(paper.id, fmt);
      } else {
        await downloadGeneratedPaperExport(paper.id, fmt, `${paper.exam_name}.${fmt}`);
      }
    } catch (err) {
      setError(err.message);
    }
  }

  const paperStatus = paper.paper_status || "Draft";
  const isLocked =
    paperStatus === "Pending HOD Approval" || paperStatus === "Approved";
  const isAiBacked =
    paper.generation_mode === "ai_syllabus" ||
    paper.generation_mode === "previous_papers";
  const statusBadgeClass =
    paperStatus === "Approved"
      ? "status-badge status-approved"
      : paperStatus === "Rejected"
      ? "status-badge status-rejected"
      : paperStatus === "Pending HOD Approval"
      ? "status-badge status-review"
      : paperStatus === "Returned for Correction"
      ? "status-badge status-processing"
      : "status-badge";

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>
            Preview: {paper.paper_heading}{" "}
            <span className={statusBadgeClass} style={{ marginLeft: 8 }}>
              {paperStatus}
            </span>
          </h1>
          <p>
            Mode: <strong>{paper.generation_mode}</strong>
            {paper.ai_provider ? ` (${paper.ai_provider})` : ""} • Marks:{" "}
            <strong>
              {paper.calculated_total_marks} / {paper.max_marks}
            </strong>
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => navigate("/teacher/create-paper")}
          >
            Back to Builder
          </button>
          {isAiBacked && !isLocked && (
            <button
              type="button"
              className="btn btn-secondary"
              disabled={busy}
              onClick={handleRegenAll}
            >
              Regenerate All (AI)
            </button>
          )}
          {!isLocked && (
            <>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={busy || !paper.marks_valid}
                onClick={handleSaveDraft}
              >
                Save as Draft
              </button>
              <button
                type="button"
                className="btn btn-primary"
                disabled={busy || !paper.marks_valid}
                onClick={handleSubmitToHod}
              >
                Submit to HOD for Approval
              </button>
            </>
          )}
          <button
            type="button"
            className="btn btn-primary"
            disabled={!paper.marks_valid}
            onClick={() => handleExport("pdf")}
          >
            {paperStatus === "Approved" ? "Download Approved PDF" : "PDF"}
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={!paper.marks_valid}
            onClick={() => handleExport("docx")}
          >
            DOCX
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={!paper.marks_valid}
            onClick={() => handleExport("png")}
          >
            PNG
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={!paper.marks_valid}
            onClick={() => handleExport("jpg")}
          >
            JPG
          </button>
        </div>
      </div>

      {isLocked && (
        <div className="alert alert-info">
          <strong>Editing Locked ({paperStatus}):</strong>{" "}
          {paperStatus === "Approved"
            ? "This paper has been approved by the HOD and is preserved unchanged. You can download it in PDF, DOCX, PNG, or JPG format."
            : "This paper is pending HOD review and cannot be edited unless the HOD returns it for correction."}
        </div>
      )}
      {paper.hod_comment && (
        <div
          className={`alert ${
            paperStatus === "Approved" ? "alert-success" : "alert-error"
          }`}
        >
          <strong>HOD Feedback ({paperStatus}):</strong> {paper.hod_comment}
        </div>
      )}

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}
      {!paper.marks_valid && (
        <div className="alert alert-error">
          <strong>Blueprint Validation Failed (PDF/DOCX Export Blocked):</strong>
          <ul style={{ margin: "6px 0 0 18px" }}>
            {paper.validation?.errors?.map((e, i) => (
              <li key={i}>{e}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="card" style={{ marginBottom: 16 }}>
        <div className="card-header">
          <h2>Header &amp; Instructions</h2>
        </div>
        <div className="card-body">
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
            <input
              className="form-control"
              value={schoolHeading}
              disabled={isLocked}
              onChange={(e) => setSchoolHeading(e.target.value)}
              placeholder="School Name Heading"
            />
            <input
              className="form-control"
              value={heading}
              disabled={isLocked}
              onChange={(e) => setHeading(e.target.value)}
              placeholder="Paper Heading"
            />
          </div>
          <textarea
            className="form-control"
            rows={2}
            style={{ marginTop: 10 }}
            value={inst}
            disabled={isLocked}
            onChange={(e) => setInst(e.target.value)}
          />
          {!isLocked && (
            <button
              type="button"
              className="btn btn-secondary"
              style={{ marginTop: 8 }}
              onClick={saveMeta}
              disabled={busy}
            >
              Save Draft Header
            </button>
          )}
        </div>
      </div>

      {paper.sections.map((sec) => (
        <div key={sec.id} className="card" style={{ marginBottom: 16 }}>
          <div className="card-header">
            <h2>
              {sec.section_name} — {sec.question_type} ({sec.num_questions} ×{" "}
              {sec.marks_per_question} = {sec.section_total_marks} Marks)
            </h2>
          </div>
          <div className="card-body">
            {sec.custom_questions.length === 0 ? (
              <div className="empty-state">
                <p>No questions in this section yet.</p>
              </div>
            ) : (
              sec.custom_questions.map((q, idx) => (
                <div
                  key={q.id}
                  style={{
                    border: "1px solid #e2e8f0",
                    borderRadius: 8,
                    padding: 12,
                    marginBottom: 10,
                  }}
                >
                  {editingQ?.id === q.id ? (
                    <div style={{ display: "grid", gap: 8 }}>
                      <textarea
                        className="form-control"
                        rows={3}
                        value={editingQ.question_text}
                        onChange={(e) =>
                          setEditingQ({ ...editingQ, question_text: e.target.value })
                        }
                      />
                      <input
                        className="form-control"
                        placeholder="OR alternative (optional)"
                        value={editingQ.or_alternative_text || ""}
                        onChange={(e) =>
                          setEditingQ({
                            ...editingQ,
                            or_alternative_text: e.target.value,
                          })
                        }
                      />
                      <div style={{ display: "flex", gap: 8 }}>
                        <input
                          type="number"
                          min={1}
                          className="form-control"
                          style={{ width: 90 }}
                          value={editingQ.marks}
                          onChange={(e) =>
                            setEditingQ({ ...editingQ, marks: e.target.value })
                          }
                        />
                        <select
                          className="form-control"
                          value={editingQ.difficulty}
                          onChange={(e) =>
                            setEditingQ({ ...editingQ, difficulty: e.target.value })
                          }
                        >
                          {DIFFS.map((d) => (
                            <option key={d}>{d}</option>
                          ))}
                        </select>
                        <button
                          type="button"
                          className="btn btn-primary"
                          onClick={handleSaveEditQ}
                        >
                          Save
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={() => setEditingQ(null)}
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <>
                      <div style={{ display: "flex", justifyContent: "space-between", gap: 10 }}>
                        <div>
                          <strong>Q{q.sequential_number}.</strong> {q.question_text}
                          {q.or_alternative_text && (
                            <div style={{ marginTop: 6, color: "#334155" }}>
                              <strong>(OR)</strong> {q.or_alternative_text}
                            </div>
                          )}
                          <div style={{ fontSize: 12, color: "#64748b", marginTop: 4 }}>
                            {q.difficulty} • {q.source_mode.toUpperCase()}
                            {q.chapter_name ? ` • ${q.chapter_name}` : ""}
                          </div>
                        </div>
                        <strong>[{q.marks} M]</strong>
                      </div>
                      {!isLocked && (
                        <div style={{ display: "flex", gap: 6, marginTop: 8, flexWrap: "wrap" }}>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() => setEditingQ({ ...q })}
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() => handleMoveQ(sec, idx, -1)}
                            disabled={idx === 0 || busy}
                          >
                            ↑
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() => handleMoveQ(sec, idx, 1)}
                            disabled={idx === sec.custom_questions.length - 1 || busy}
                          >
                            ↓
                          </button>
                          {isAiBacked && (
                            <button
                              type="button"
                              className="btn btn-secondary"
                              onClick={() => handleRegenOne(q.id)}
                              disabled={busy}
                            >
                              Regenerate
                            </button>
                          )}
                          <button
                            type="button"
                            className="btn btn-danger"
                            onClick={() => handleDeleteQ(q.id)}
                            disabled={busy}
                          >
                            Delete
                          </button>
                        </div>
                      )}
                    </>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      ))}

      {!isLocked && (
        <div className="card" style={{ marginBottom: 16 }}>
          <div className="card-header">
            <h2>Add Manual Question</h2>
          </div>
          <div className="card-body">
            <form onSubmit={handleAddManualQ}>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 120px", gap: 10 }}>
                <select
                  className="form-control"
                  value={newQSectionId}
                  onChange={(e) => {
                    setNewQSectionId(e.target.value);
                    const sec = paper.sections.find((s) => String(s.id) === e.target.value);
                    if (sec) setNewQMarks(sec.marks_per_question);
                  }}
                >
                  {paper.sections.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.section_name} ({s.question_type})
                    </option>
                  ))}
                </select>
                <input
                  type="number"
                  min={1}
                  className="form-control"
                  value={newQMarks}
                  onChange={(e) => setNewQMarks(e.target.value)}
                />
              </div>
              <textarea
                className="form-control"
                rows={2}
                style={{ marginTop: 8 }}
                placeholder="Enter new question text..."
                value={newQText}
                onChange={(e) => setNewQText(e.target.value)}
                required
              />
              <input
                className="form-control"
                style={{ marginTop: 8 }}
                placeholder="Optional OR alternative text"
                value={newQOr}
                onChange={(e) => setNewQOr(e.target.value)}
              />
              <button type="submit" className="btn btn-primary" style={{ marginTop: 8 }} disabled={busy}>
                Add Question
              </button>
            </form>
          </div>
        </div>
      )}

      {paper.approval_history?.length > 0 && (
        <div className="card" style={{ marginBottom: 16 }}>
          <div className="card-header">
            <h2>HOD Approval History</h2>
          </div>
          <div className="card-body">
            <ul style={{ margin: 0, paddingLeft: 18 }}>
              {paper.approval_history.map((h) => (
                <li key={h.id} style={{ fontSize: 13, marginBottom: 4 }}>
                  <strong>{h.decision}</strong> by {h.actor_name} ({h.actor_role})
                  {h.comment ? ` — ${h.comment}` : ""}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {history.length > 0 && (
        <div className="card">
          <div className="card-header">
            <h2>Generation History</h2>
          </div>
          <div className="card-body">
            <ul style={{ margin: 0, paddingLeft: 18 }}>
              {history.map((h) => (
                <li key={h.id} style={{ fontSize: 13, marginBottom: 4 }}>
                  <strong>{h.action}</strong>: {h.details}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
