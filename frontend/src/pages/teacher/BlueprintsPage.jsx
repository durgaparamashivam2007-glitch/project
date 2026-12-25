import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import ClassGroupSubjectFields from "../../components/ClassGroupSubjectFields";
import {
  createBlueprint,
  deleteBlueprint,
  fetchBlueprints,
  fetchSchoolGroups,
  fetchSyllabusDetail,
  fetchSyllabuses,
  updateBlueprint,
} from "../../services/api";

const YEARS = ["2024-2025", "2025-2026", "2026-2027"];
const QTYPES = ["MCQ", "Very Short Answer", "Short Answer", "Long Answer"];

const EMPTY_FORM = {
  id: null,
  name: "",
  board_name: "Tamil Nadu State Board (Samacheer Kalvi)",
  class_name: "Class 10",
  group_id: "",
  subject_id: "",
  medium: "English",
  subject: "Mathematics",
  academic_year: "2025-2026",
  exam_name: "Model Examination",
  max_marks: 100,
  duration: "3 Hours",
  instructions:
    "1. Read all questions carefully before answering.\n2. Internal OR choices carry marks once; answer only one option.",
  syllabus_id: "",
  sections: [
    {
      section_name: "PART - I",
      question_type: "MCQ",
      num_questions: 10,
      marks_per_question: 1,
      allow_internal_or: false,
      allow_duplicates: false,
    },
    {
      section_name: "PART - II",
      question_type: "Very Short Answer",
      num_questions: 10,
      marks_per_question: 2,
      allow_internal_or: false,
      allow_duplicates: false,
    },
    {
      section_name: "PART - III",
      question_type: "Short Answer",
      num_questions: 8,
      marks_per_question: 5,
      allow_internal_or: true,
      allow_duplicates: false,
    },
    {
      section_name: "PART - IV",
      question_type: "Long Answer",
      num_questions: 3,
      marks_per_question: 10,
      allow_internal_or: true,
      allow_duplicates: false,
    },
  ],
  unit_weightage: [],
  chapter_weightage: [],
  difficulty_distribution: { Easy: 30, Medium: 50, Difficult: 20 },
};

export default function BlueprintsPage() {
  const navigate = useNavigate();
  const [blueprints, setBlueprints] = useState([]);
  const [syllabuses, setSyllabuses] = useState([]);
  const [schoolGroups, setSchoolGroups] = useState([]);
  const [form, setForm] = useState(EMPTY_FORM);
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function loadAll() {
    setLoading(true);
    try {
      const [bps, syls, grps] = await Promise.all([
        fetchBlueprints(),
        fetchSyllabuses(),
        fetchSchoolGroups({ class_name: "Class 12", active_only: true }).catch(() => []),
      ]);
      setBlueprints(bps);
      setSyllabuses(syls);
      setSchoolGroups(grps || []);
    } catch (err) {
      setError(err.message || "Failed to load blueprints.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  const sectionTotal = form.sections.reduce(
    (sum, s) => sum + (Number(s.num_questions) || 0) * (Number(s.marks_per_question) || 0),
    0
  );
  const unitTotal = form.unit_weightage.reduce(
    (sum, u) => sum + (Number(u.marks) || 0),
    0
  );
  const chapterTotal = form.chapter_weightage.reduce(
    (sum, c) => sum + (Number(c.marks) || 0),
    0
  );
  const diffTotal =
    (Number(form.difficulty_distribution.Easy) || 0) +
    (Number(form.difficulty_distribution.Medium) || 0) +
    (Number(form.difficulty_distribution.Difficult) || 0);

  const typeDist = form.sections.reduce((acc, s) => {
    const val = (Number(s.num_questions) || 0) * (Number(s.marks_per_question) || 0);
    acc[s.question_type] = (acc[s.question_type] || 0) + val;
    return acc;
  }, {});

  const validationErrors = [];
  if (Number(form.max_marks) <= 0)
    validationErrors.push("Maximum marks must be greater than 0.");
  if (sectionTotal !== Number(form.max_marks))
    validationErrors.push(
      `Total section marks (${sectionTotal}) must equal Maximum Marks (${form.max_marks}).`
    );
  if (form.unit_weightage.length > 0 && unitTotal !== Number(form.max_marks))
    validationErrors.push(
      `Unit-wise weightage (${unitTotal}) must equal Maximum Marks (${form.max_marks}).`
    );
  if (form.chapter_weightage.length > 0 && chapterTotal !== Number(form.max_marks))
    validationErrors.push(
      `Chapter-wise weightage (${chapterTotal}) must equal Maximum Marks (${form.max_marks}).`
    );
  if (diffTotal !== 100)
    validationErrors.push(
      `Difficulty percentages must sum to 100% (currently ${diffTotal}%).`
    );

  function startCreate() {
    setForm({ ...EMPTY_FORM, id: null });
    setShowForm(true);
    setError("");
    setSuccess("");
  }

  function startEdit(bp) {
    setForm({
      id: bp.id,
      name: bp.name,
      board_name: bp.board_name,
      class_name: bp.class_name,
      group_id: bp.group_id ? String(bp.group_id) : "",
      subject_id: bp.subject_id ? String(bp.subject_id) : "",
      medium: bp.medium,
      subject: bp.subject,
      academic_year: bp.academic_year,
      exam_name: bp.exam_name,
      max_marks: Number(bp.max_marks) || 50,
      duration: bp.duration,
      instructions: bp.instructions || "",
      syllabus_id: bp.syllabus_id ? String(bp.syllabus_id) : "",
      sections: bp.sections.map((s) => ({
        section_name: s.section_name,
        question_type: s.question_type,
        num_questions: s.num_questions,
        marks_per_question: s.marks_per_question,
        allow_internal_or: Boolean(s.allow_internal_or),
        allow_duplicates: Boolean(s.allow_duplicates),
      })),
      unit_weightage: (bp.unit_weightage || []).map((u) => ({
        unit_number: u.unit_number,
        unit_name: u.unit_name,
        marks: u.marks,
      })),
      chapter_weightage: (bp.chapter_weightage || []).map((c) => ({
        chapter_name: c.chapter_name,
        unit_name: c.unit_name || "",
        marks: c.marks,
        num_questions: c.num_questions || 1,
      })),
      difficulty_distribution: bp.difficulty_distribution || {
        Easy: 30,
        Medium: 50,
        Difficult: 20,
      },
    });
    setShowForm(true);
    setError("");
    setSuccess("");
  }

  async function handleSave(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    if (!Number(form.max_marks) || Number(form.max_marks) <= 0) {
      setError("Please enter a valid positive Maximum Marks value.");
      return;
    }
    setSaving(true);
    try {
      const payload = {
        name: form.name.trim(),
        board_name: form.board_name,
        class_name: form.class_name,
        group_id: form.class_name === "Class 12" && form.group_id ? Number(form.group_id) : null,
        subject_id: form.class_name === "Class 12" && form.subject_id ? Number(form.subject_id) : null,
        medium: form.medium,
        subject: form.subject,
        academic_year: form.academic_year,
        exam_name: form.exam_name.trim(),
        max_marks: Number(form.max_marks),
        duration: form.duration.trim(),
        instructions: form.instructions,
        syllabus_id: form.syllabus_id ? Number(form.syllabus_id) : null,
        sections: form.sections.map((s) => ({
          section_name: s.section_name.trim(),
          question_type: s.question_type,
          num_questions: Number(s.num_questions),
          marks_per_question: Number(s.marks_per_question),
          allow_internal_or: Boolean(s.allow_internal_or),
          allow_duplicates: Boolean(s.allow_duplicates),
        })),
        unit_weightage: form.unit_weightage.map((u) => ({
          unit_number: String(u.unit_number),
          unit_name: String(u.unit_name),
          marks: Number(u.marks),
        })),
        chapter_weightage: form.chapter_weightage.map((c) => ({
          chapter_name: String(c.chapter_name),
          unit_name: String(c.unit_name || ""),
          marks: Number(c.marks),
          num_questions: Number(c.num_questions || 0),
        })),
        difficulty_distribution: {
          Easy: Number(form.difficulty_distribution.Easy),
          Medium: Number(form.difficulty_distribution.Medium),
          Difficult: Number(form.difficulty_distribution.Difficult),
        },
      };
      const saved = form.id
        ? await updateBlueprint(form.id, payload)
        : await createBlueprint(payload);
      await loadAll();
      setSuccess(`Blueprint '${saved.name}' saved successfully.`);
      setShowForm(false);
    } catch (err) {
      setError(err.message || "Failed to save blueprint.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(bp) {
    if (!window.confirm(`Are you sure you want to delete blueprint "${bp.name}"?`)) {
      return;
    }
    try {
      await deleteBlueprint(bp.id);
      setBlueprints((prev) => prev.filter((x) => x.id !== bp.id));
      setSuccess(`Blueprint '${bp.name}' deleted.`);
    } catch (err) {
      setError(err.message || "Failed to delete blueprint.");
    }
  }

  async function applySyllabusUnits() {
    if (!form.syllabus_id) return;
    setError("");
    try {
      const syl = await fetchSyllabusDetail(form.syllabus_id);
      if (!syl || !syl.units?.length) {
        setError("Selected syllabus has no extracted units yet. Add units manually or edit the syllabus first.");
        return;
      }
      const perUnit = Math.floor(Number(form.max_marks) / syl.units.length);
      const units = syl.units.map((u, idx) => ({
        unit_number: u.unit_number,
        unit_name: u.unit_name,
        marks:
          idx === syl.units.length - 1
            ? Number(form.max_marks) - perUnit * (syl.units.length - 1)
            : perUnit,
      }));
      const chapters = [];
      syl.units.forEach((u) => {
        (u.chapters || []).slice(0, 20).forEach((c) => {
          chapters.push({
            chapter_name: c.chapter_name,
            unit_name: u.unit_name,
            marks: 0,
            num_questions: 1,
          });
        });
      });
      setForm((prev) => ({
        ...prev,
        class_name: syl.class_name,
        subject: syl.subject,
        unit_weightage: units,
        chapter_weightage: chapters,
      }));
    } catch (err) {
      setError(err.message || "Failed to load syllabus units.");
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Reusable Blueprints</h1>
          <p>
            Design, validate, and reuse exam blueprints with section marks, unit &amp;
            chapter weightage, question types, difficulty balance, and internal OR
            choices (any custom maximum marks, e.g. 10, 25, 50, 75, 80, 100, 150).
          </p>
        </div>
        <button type="button" className="btn btn-primary" onClick={startCreate}>
          + Create Blueprint
        </button>
      </div>

      {error && (
        <div
          className="alert alert-error"
          style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10 }}
        >
          <span>{error}</span>
          <button type="button" className="btn btn-secondary btn-sm" onClick={loadAll}>
            Retry
          </button>
        </div>
      )}
      {success && <div className="alert alert-success">{success}</div>}

      {showForm && (
        <div className="card" style={{ marginBottom: 20 }}>
          <div
            className="card-header"
            style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
          >
            <h2>{form.id ? "Edit Blueprint" : "Create New Blueprint"}</h2>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setShowForm(false)}
            >
              Cancel
            </button>
          </div>
          <div className="card-body">
            <form onSubmit={handleSave}>
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
                  gap: 12,
                }}
              >
                <div className="form-group">
                  <label>Blueprint Name</label>
                  <input
                    className="form-control"
                    required
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    placeholder="e.g. Class 10 Maths Public Pattern"
                  />
                </div>
                <ClassGroupSubjectFields
                  className={form.class_name}
                  groupId={form.group_id}
                  subject={form.subject}
                  subjectId={form.subject_id}
                  groups={schoolGroups}
                  groupsLoading={loading}
                  onClassChange={(nextClass) =>
                    setForm({
                      ...form,
                      class_name: nextClass,
                      group_id: "",
                      subject_id: "",
                      subject: nextClass === "Class 10" ? "Mathematics" : "",
                    })
                  }
                  onGroupChange={(chosen) =>
                    setForm({
                      ...form,
                      group_id: chosen ? String(chosen.id) : "",
                      subject_id: "",
                      subject: "",
                    })
                  }
                  onSubjectChange={({ name, id }) =>
                    setForm({
                      ...form,
                      subject: name,
                      subject_id: id ? String(id) : "",
                    })
                  }
                />
                <div className="form-group">
                  <label>Academic Year</label>
                  <select
                    className="form-control"
                    value={form.academic_year}
                    onChange={(e) => setForm({ ...form, academic_year: e.target.value })}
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
                    value={form.exam_name}
                    onChange={(e) => setForm({ ...form, exam_name: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Maximum Marks (Custom)</label>
                  <div style={{ display: "flex", gap: 6 }}>
                    <input
                      type="number"
                      min={1}
                      className="form-control"
                      required
                      placeholder="e.g. 50, 75, 100, 150"
                      value={form.max_marks}
                      onChange={(e) =>
                        setForm({
                          ...form,
                          max_marks: Math.max(0, Number(e.target.value) || 0),
                        })
                      }
                    />
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      title="Set Maximum Marks equal to current section total"
                      onClick={() =>
                        setForm((prev) => ({
                          ...prev,
                          max_marks: sectionTotal || prev.max_marks,
                        }))
                      }
                    >
                      Use {sectionTotal}
                    </button>
                  </div>
                </div>
                <div className="form-group">
                  <label>Time Duration</label>
                  <input
                    className="form-control"
                    required
                    value={form.duration}
                    onChange={(e) => setForm({ ...form, duration: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label>Link Syllabus (optional)</label>
                  <div style={{ display: "flex", gap: 6 }}>
                    <select
                      className="form-control"
                      value={form.syllabus_id}
                      onChange={(e) => setForm({ ...form, syllabus_id: e.target.value })}
                    >
                      <option value="">-- None --</option>
                      {syllabuses.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.title}
                        </option>
                      ))}
                    </select>
                    {form.syllabus_id && (
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={applySyllabusUnits}
                      >
                        Import Units
                      </button>
                    )}
                  </div>
                </div>
              </div>

              <div className="form-group">
                <label>Examination Instructions</label>
                <textarea
                  className="form-control"
                  rows={2}
                  value={form.instructions}
                  onChange={(e) => setForm({ ...form, instructions: e.target.value })}
                />
              </div>

              <h3>Sections &amp; Question Distribution</h3>
              <p style={{ fontSize: 12, color: "#64748b", marginTop: -4 }}>
                Internal OR alternatives are counted as one question slot and do NOT
                increase total section marks.
              </p>
              {form.sections.map((sec, idx) => (
                <div
                  key={idx}
                  style={{
                    display: "grid",
                    gridTemplateColumns: "1.2fr 1.2fr 90px 90px 100px auto auto",
                    gap: 8,
                    alignItems: "center",
                    marginBottom: 8,
                  }}
                >
                  <input
                    className="form-control"
                    value={sec.section_name}
                    placeholder="Section name"
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        sections: prev.sections.map((s, i) =>
                          i === idx ? { ...s, section_name: e.target.value } : s
                        ),
                      }))
                    }
                  />
                  <select
                    className="form-control"
                    value={sec.question_type}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        sections: prev.sections.map((s, i) =>
                          i === idx ? { ...s, question_type: e.target.value } : s
                        ),
                      }))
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
                    title="Number of questions"
                    value={sec.num_questions}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        sections: prev.sections.map((s, i) =>
                          i === idx ? { ...s, num_questions: Number(e.target.value) } : s
                        ),
                      }))
                    }
                  />
                  <input
                    type="number"
                    min={1}
                    className="form-control"
                    title="Marks per question"
                    value={sec.marks_per_question}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        sections: prev.sections.map((s, i) =>
                          i === idx
                            ? { ...s, marks_per_question: Number(e.target.value) }
                            : s
                        ),
                      }))
                    }
                  />
                  <div style={{ fontWeight: 600, fontSize: 13 }}>
                    = {(Number(sec.num_questions) || 0) * (Number(sec.marks_per_question) || 0)}{" "}
                    M
                  </div>
                  <label style={{ fontSize: 12, display: "flex", gap: 4, alignItems: "center" }}>
                    <input
                      type="checkbox"
                      checked={sec.allow_internal_or}
                      onChange={(e) =>
                        setForm((prev) => ({
                          ...prev,
                          sections: prev.sections.map((s, i) =>
                            i === idx ? { ...s, allow_internal_or: e.target.checked } : s
                          ),
                        }))
                      }
                    />
                    OR
                  </label>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() =>
                      setForm((prev) => ({
                        ...prev,
                        sections: prev.sections.filter((_, i) => i !== idx),
                      }))
                    }
                    disabled={form.sections.length <= 1}
                  >
                    ×
                  </button>
                </div>
              ))}
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() =>
                  setForm((prev) => ({
                    ...prev,
                    sections: [
                      ...prev.sections,
                      {
                        section_name: `PART - ${prev.sections.length + 1}`,
                        question_type: "Short Answer",
                        num_questions: 1,
                        marks_per_question: 5,
                        allow_internal_or: false,
                        allow_duplicates: false,
                      },
                    ],
                  }))
                }
              >
                + Add Section
              </button>

              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))",
                  gap: 16,
                  marginTop: 18,
                }}
              >
                <div style={{ border: "1px solid #e2e8f0", borderRadius: 8, padding: 12 }}>
                  <h4 style={{ marginTop: 0 }}>Difficulty Distribution (%)</h4>
                  {["Easy", "Medium", "Difficult"].map((lvl) => (
                    <div
                      key={lvl}
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        marginBottom: 8,
                      }}
                    >
                      <label>{lvl}</label>
                      <input
                        type="number"
                        min={0}
                        max={100}
                        className="form-control"
                        style={{ width: 90 }}
                        value={form.difficulty_distribution[lvl]}
                        onChange={(e) =>
                          setForm((prev) => ({
                            ...prev,
                            difficulty_distribution: {
                              ...prev.difficulty_distribution,
                              [lvl]: Number(e.target.value),
                            },
                          }))
                        }
                      />
                    </div>
                  ))}
                  <div style={{ fontSize: 12, fontWeight: 600 }}>
                    Total: {diffTotal}%
                  </div>
                </div>

                <div style={{ border: "1px solid #e2e8f0", borderRadius: 8, padding: 12 }}>
                  <h4 style={{ marginTop: 0 }}>Question Type Distribution</h4>
                  {Object.entries(typeDist).map(([t, m]) => (
                    <div
                      key={t}
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        fontSize: 13,
                        marginBottom: 6,
                      }}
                    >
                      <span>{t}</span>
                      <strong>{m} marks</strong>
                    </div>
                  ))}
                  <div style={{ borderTop: "1px solid #e2e8f0", paddingTop: 6, fontWeight: 700 }}>
                    Section Total: {sectionTotal} / {form.max_marks} marks
                  </div>
                </div>
              </div>

              <div style={{ marginTop: 18 }}>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <h4 style={{ margin: 0 }}>
                    Unit-wise Weightage ({unitTotal} / {form.max_marks} marks)
                  </h4>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() =>
                      setForm((prev) => ({
                        ...prev,
                        unit_weightage: [
                          ...prev.unit_weightage,
                          {
                            unit_number: String(prev.unit_weightage.length + 1),
                            unit_name: "",
                            marks: 0,
                          },
                        ],
                      }))
                    }
                  >
                    + Add Unit
                  </button>
                </div>
                {form.unit_weightage.map((u, idx) => (
                  <div
                    key={idx}
                    style={{
                      display: "grid",
                      gridTemplateColumns: "80px 1fr 100px 70px auto",
                      gap: 8,
                      alignItems: "center",
                      marginTop: 8,
                    }}
                  >
                    <input
                      className="form-control"
                      placeholder="Unit #"
                      value={u.unit_number}
                      onChange={(e) =>
                        setForm((prev) => ({
                          ...prev,
                          unit_weightage: prev.unit_weightage.map((x, i) =>
                            i === idx ? { ...x, unit_number: e.target.value } : x
                          ),
                        }))
                      }
                    />
                    <input
                      className="form-control"
                      placeholder="Unit name"
                      value={u.unit_name}
                      onChange={(e) =>
                        setForm((prev) => ({
                          ...prev,
                          unit_weightage: prev.unit_weightage.map((x, i) =>
                            i === idx ? { ...x, unit_name: e.target.value } : x
                          ),
                        }))
                      }
                    />
                    <input
                      type="number"
                      min={0}
                      className="form-control"
                      placeholder="Marks"
                      value={u.marks}
                      onChange={(e) =>
                        setForm((prev) => ({
                          ...prev,
                          unit_weightage: prev.unit_weightage.map((x, i) =>
                            i === idx ? { ...x, marks: Number(e.target.value) } : x
                          ),
                        }))
                      }
                    />
                    <span style={{ fontSize: 12 }}>
                      {form.max_marks > 0
                        ? `${Math.round(((Number(u.marks) || 0) / form.max_marks) * 100)}%`
                        : "0%"}
                    </span>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() =>
                        setForm((prev) => ({
                          ...prev,
                          unit_weightage: prev.unit_weightage.filter((_, i) => i !== idx),
                        }))
                      }
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>

              <div style={{ marginTop: 18 }}>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <h4 style={{ margin: 0 }}>
                    Chapter-wise Weightage ({chapterTotal} / {form.max_marks} marks)
                  </h4>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() =>
                      setForm((prev) => ({
                        ...prev,
                        chapter_weightage: [
                          ...prev.chapter_weightage,
                          { chapter_name: "", unit_name: "", marks: 0, num_questions: 1 },
                        ],
                      }))
                    }
                  >
                    + Add Chapter
                  </button>
                </div>
                {form.chapter_weightage.map((c, idx) => (
                  <div
                    key={idx}
                    style={{
                      display: "grid",
                      gridTemplateColumns: "1.2fr 1fr 90px 90px auto",
                      gap: 8,
                      alignItems: "center",
                      marginTop: 8,
                    }}
                  >
                    <input
                      className="form-control"
                      placeholder="Chapter name"
                      value={c.chapter_name}
                      onChange={(e) =>
                        setForm((prev) => ({
                          ...prev,
                          chapter_weightage: prev.chapter_weightage.map((x, i) =>
                            i === idx ? { ...x, chapter_name: e.target.value } : x
                          ),
                        }))
                      }
                    />
                    <input
                      className="form-control"
                      placeholder="Unit name"
                      value={c.unit_name}
                      onChange={(e) =>
                        setForm((prev) => ({
                          ...prev,
                          chapter_weightage: prev.chapter_weightage.map((x, i) =>
                            i === idx ? { ...x, unit_name: e.target.value } : x
                          ),
                        }))
                      }
                    />
                    <input
                      type="number"
                      min={0}
                      className="form-control"
                      title="Marks"
                      value={c.marks}
                      onChange={(e) =>
                        setForm((prev) => ({
                          ...prev,
                          chapter_weightage: prev.chapter_weightage.map((x, i) =>
                            i === idx ? { ...x, marks: Number(e.target.value) } : x
                          ),
                        }))
                      }
                    />
                    <input
                      type="number"
                      min={0}
                      className="form-control"
                      title="# Questions"
                      value={c.num_questions}
                      onChange={(e) =>
                        setForm((prev) => ({
                          ...prev,
                          chapter_weightage: prev.chapter_weightage.map((x, i) =>
                            i === idx ? { ...x, num_questions: Number(e.target.value) } : x
                          ),
                        }))
                      }
                    />
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() =>
                        setForm((prev) => ({
                          ...prev,
                          chapter_weightage: prev.chapter_weightage.filter(
                            (_, i) => i !== idx
                          ),
                        }))
                      }
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>

              {validationErrors.length > 0 && (
                <div className="alert alert-error" style={{ marginTop: 14 }}>
                  <strong>Validation warnings:</strong>
                  <ul style={{ margin: "6px 0 0 18px" }}>
                    {validationErrors.map((e, i) => (
                      <li key={i}>{e}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div style={{ marginTop: 16 }}>
                <button type="submit" className="btn btn-primary" disabled={saving}>
                  {saving ? "Saving..." : "Save Blueprint"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <h2>Saved Blueprints ({blueprints.length})</h2>
        </div>
        <div className="card-body">
          {loading ? (
            <div>Loading blueprints...</div>
          ) : blueprints.length === 0 ? (
            <div className="empty-state">
              <p>No blueprints saved yet. Click "Create Blueprint" to build one.</p>
            </div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Class / Subject</th>
                    <th>Marks</th>
                    <th>Sections</th>
                    <th>Valid</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {blueprints.map((bp) => (
                    <tr key={bp.id}>
                      <td>
                        <strong>{bp.name}</strong>
                        <div style={{ fontSize: 12, color: "#64748b" }}>
                          {bp.exam_name} • {bp.duration}
                        </div>
                      </td>
                      <td>
                        {bp.class_name}
                        {bp.group_name ? ` (${bp.group_name})` : ""} — {bp.subject}
                      </td>
                      <td>{bp.max_marks}</td>
                      <td>{bp.sections?.length || 0}</td>
                      <td>
                        <span className="status-badge">
                          {bp.validation?.valid ? "Valid" : "Needs Fix"}
                        </span>
                      </td>
                      <td>
                        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                          <button
                            type="button"
                            className="btn btn-primary"
                            onClick={() =>
                              navigate(`/teacher/create-paper?blueprintId=${bp.id}`)
                            }
                          >
                            Use Blueprint
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() => startEdit(bp)}
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            className="btn btn-danger"
                            onClick={() => handleDelete(bp)}
                          >
                            Delete
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
