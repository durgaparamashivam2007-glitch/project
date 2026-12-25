import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import ClassGroupSubjectFields from "../../components/ClassGroupSubjectFields";
import {
  createGeneratedPaper,
  fetchAIStatus,
  fetchBlueprints,
  fetchSchoolGroups,
  fetchSyllabuses,
  generateAIPaper,
} from "../../services/api";

const YEARS = ["2024-2025", "2025-2026", "2026-2027"];
const DIFFS = ["Easy", "Medium", "Difficult"];

export function SavedBlueprintSummary({ blueprint }) {
  if (!blueprint) return null;
  const diff = blueprint.difficulty_distribution || {};
  const units = blueprint.unit_weightage || [];
  const chapters = blueprint.chapter_weightage || [];
  const sections = blueprint.sections || [];

  return (
    <div
      style={{
        border: "1px solid #bfdbfe",
        background: "#f8fbff",
        borderRadius: 10,
        padding: 16,
        marginTop: 14,
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 8,
          marginBottom: 12,
        }}
      >
        <div>
          <h3 style={{ margin: 0, color: "#0f2942" }}>{blueprint.name}</h3>
          <div style={{ fontSize: 12.5, color: "#475569", marginTop: 2 }}>
            {blueprint.class_name}
            {blueprint.group_name ? ` (${blueprint.group_name})` : ""} •{" "}
            {blueprint.subject} • {blueprint.exam_name} • {blueprint.academic_year}
          </div>
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <span className="status-badge status-approved">
            Total: {blueprint.max_marks} Marks
          </span>
          <span className="status-badge">{blueprint.duration}</span>
        </div>
      </div>

      <div className="table-responsive" style={{ marginBottom: 12 }}>
        <table className="data-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Section</th>
              <th>Question Type</th>
              <th>Questions</th>
              <th>Marks / Q</th>
              <th>Section Total</th>
              <th>Internal Choice</th>
            </tr>
          </thead>
          <tbody>
            {sections.map((s, idx) => (
              <tr key={s.id || idx}>
                <td>{idx + 1}</td>
                <td>
                  <strong>{s.section_name}</strong>
                </td>
                <td>{s.question_type}</td>
                <td>{s.num_questions}</td>
                <td>{s.marks_per_question}</td>
                <td>
                  <strong>{s.section_total_marks} Marks</strong>
                </td>
                <td>{s.allow_internal_or ? "OR Pattern Enabled" : "No OR"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
          gap: 12,
          fontSize: 13,
        }}
      >
        <div style={{ background: "#ffffff", border: "1px solid #e2e8f0", borderRadius: 8, padding: 10 }}>
          <strong style={{ display: "block", marginBottom: 4 }}>
            Difficulty Distribution
          </strong>
          <div>Easy: {diff.Easy ?? 0}%</div>
          <div>Medium: {diff.Medium ?? 0}%</div>
          <div>Difficult: {diff.Difficult ?? 0}%</div>
        </div>

        <div style={{ background: "#ffffff", border: "1px solid #e2e8f0", borderRadius: 8, padding: 10 }}>
          <strong style={{ display: "block", marginBottom: 4 }}>
            Unit-wise Weightage
          </strong>
          {units.length === 0 ? (
            <div style={{ color: "#64748b" }}>No unit weightage specified.</div>
          ) : (
            units.map((u, idx) => (
              <div key={idx}>
                Unit {u.unit_number}: {u.unit_name} — <strong>{u.marks}M</strong>
                {u.percentage !== undefined ? ` (${u.percentage}%)` : ""}
              </div>
            ))
          )}
        </div>

        <div style={{ background: "#ffffff", border: "1px solid #e2e8f0", borderRadius: 8, padding: 10 }}>
          <strong style={{ display: "block", marginBottom: 4 }}>
            Chapter-wise Weightage
          </strong>
          {chapters.length === 0 ? (
            <div style={{ color: "#64748b" }}>No chapter weightage specified.</div>
          ) : (
            chapters.map((c, idx) => (
              <div key={idx}>
                {c.chapter_name}: <strong>{c.marks}M</strong> ({c.num_questions} Q)
              </div>
            ))
          )}
        </div>
      </div>

      {blueprint.instructions && (
        <div style={{ marginTop: 10, fontSize: 12.5, color: "#334155" }}>
          <strong>Instructions:</strong>{" "}
          <span style={{ whiteSpace: "pre-line" }}>{blueprint.instructions}</span>
        </div>
      )}
    </div>
  );
}

export function SavedBlueprintPicker({
  className,
  groupId,
  subject,
  blueprints,
  selectedBlueprintId,
  onSelectBlueprint,
  loading = false,
}) {
  const isClass12 = className === "Class 12";
  const matching = blueprints.filter((bp) => {
    if (className && bp.class_name !== className) return false;
    if (isClass12) {
      if (!groupId) return false;
      if (String(bp.group_id || "") !== String(groupId)) return false;
    }
    if (subject && (bp.subject || "").toLowerCase() !== subject.toLowerCase()) {
      return false;
    }
    return true;
  });

  const selectedBp =
    matching.find((bp) => String(bp.id) === String(selectedBlueprintId)) || null;

  return (
    <div>
      <div className="form-group" style={{ marginBottom: 8 }}>
        <label>Select Existing Saved Blueprint *</label>
        {loading ? (
          <div style={{ fontSize: 13, color: "#64748b" }}>
            Loading saved blueprints...
          </div>
        ) : isClass12 && !groupId ? (
          <div style={{ fontSize: 13, color: "#64748b" }}>
            Select a Class 12 academic group and subject to view matching blueprints.
          </div>
        ) : !subject ? (
          <div style={{ fontSize: 13, color: "#64748b" }}>
            Select a subject to view matching saved blueprints.
          </div>
        ) : matching.length === 0 ? (
          <div className="alert alert-error" role="alert" style={{ marginTop: 4 }}>
            <strong>
              No saved blueprint found for {className}
              {isClass12 && groupId ? " (selected group)" : ""} — {subject}.
            </strong>{" "}
            Please create a blueprint first in{" "}
            <Link to="/teacher/blueprints" style={{ fontWeight: 700, textDecoration: "underline" }}>
              Blueprint Management
            </Link>{" "}
            before generating this question paper.
          </div>
        ) : (
          <select
            className="form-control"
            value={selectedBlueprintId}
            onChange={(e) => {
              const bp = matching.find((b) => String(b.id) === e.target.value);
              onSelectBlueprint(bp || null);
            }}
            required
          >
            <option value="">-- Select a saved blueprint --</option>
            {matching.map((bp) => (
              <option key={bp.id} value={bp.id}>
                {bp.name} — {bp.max_marks} Marks ({bp.sections?.length || 0} sections,{" "}
                {bp.duration})
              </option>
            ))}
          </select>
        )}
      </div>

      {selectedBp && <SavedBlueprintSummary blueprint={selectedBp} />}
    </div>
  );
}

export function AISyllabusFromBlueprintPanel({ initialBlueprintId, onCreated }) {
  const [aiStatus, setAiStatus] = useState(null);
  const [syllabuses, setSyllabuses] = useState([]);
  const [blueprints, setBlueprints] = useState([]);
  const [schoolGroups, setSchoolGroups] = useState([]);
  const [loadingMeta, setLoadingMeta] = useState(true);

  const [className, setClassName] = useState("Class 10");
  const [groupId, setGroupId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [subject, setSubject] = useState("Mathematics");
  const [academicYear, setAcademicYear] = useState("2025-2026");
  const [examName, setExamName] = useState("");
  const [examDate, setExamDate] = useState("");
  const [syllabusId, setSyllabusId] = useState("");
  const [selectedBlueprint, setSelectedBlueprint] = useState(null);

  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");

  function loadOptions() {
    setLoadingMeta(true);
    setError("");
    Promise.all([
      fetchAIStatus(),
      fetchSyllabuses(),
      fetchBlueprints(),
      fetchSchoolGroups({ class_name: "Class 12", active_only: true }).catch(() => []),
    ])
      .then(([status, syls, bps, grps]) => {
        setAiStatus(status);
        setSyllabuses(syls || []);
        setBlueprints(bps || []);
        setSchoolGroups(grps || []);
        if (initialBlueprintId) {
          const bp = (bps || []).find(
            (b) => String(b.id) === String(initialBlueprintId)
          );
          if (bp) {
            setClassName(bp.class_name);
            setGroupId(bp.group_id ? String(bp.group_id) : "");
            setSubjectId(bp.subject_id ? String(bp.subject_id) : "");
            setSubject(bp.subject);
            setAcademicYear(bp.academic_year);
            setExamName(bp.exam_name);
            setSelectedBlueprint(bp);
            if (bp.syllabus_id) setSyllabusId(String(bp.syllabus_id));
          }
        }
      })
      .catch((err) => setError(err.message || "Failed to load saved data."))
      .finally(() => setLoadingMeta(false));
  }

  useEffect(() => {
    loadOptions();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialBlueprintId]);

  const isClass12 = className === "Class 12";
  const matchingSyllabuses = syllabuses.filter((s) => {
    if (s.class_name !== className) return false;
    if (isClass12 && String(s.group_id || "") !== String(groupId || "")) return false;
    if ((s.subject || "").toLowerCase() !== (subject || "").toLowerCase()) return false;
    return true;
  });

  function handleSelectBlueprint(bp) {
    setSelectedBlueprint(bp);
    if (bp) {
      setAcademicYear(bp.academic_year || academicYear);
      setExamName(bp.exam_name || examName);
      if (bp.syllabus_id && !syllabusId) {
        setSyllabusId(String(bp.syllabus_id));
      }
    }
  }

  async function handleGenerate(e) {
    e.preventDefault();
    if (generating) return;
    setError("");
    if (isClass12 && !groupId) {
      setError("Please select a Class 12 academic group.");
      return;
    }
    if (!subject) {
      setError("Please select a subject.");
      return;
    }
    if (!syllabusId) {
      setError("Please select an existing uploaded syllabus.");
      return;
    }
    if (!selectedBlueprint) {
      setError(`Please select a saved blueprint for ${className} — ${subject}.`);
      return;
    }
    setGenerating(true);
    try {
      const created = await generateAIPaper({
        board_name:
          selectedBlueprint.board_name ||
          "Tamil Nadu State Board (Samacheer Kalvi)",
        class_name: className,
        group_id: isClass12 && groupId ? Number(groupId) : null,
        subject_id: isClass12 && subjectId ? Number(subjectId) : null,
        medium: selectedBlueprint.medium || "English",
        subject,
        academic_year: academicYear,
        exam_name: examName.trim() || selectedBlueprint.exam_name,
        paper_heading: (examName.trim() || selectedBlueprint.exam_name).toUpperCase(),
        exam_date: examDate || null,
        duration: selectedBlueprint.duration,
        max_marks: selectedBlueprint.max_marks,
        instructions: selectedBlueprint.instructions || "",
        syllabus_id: Number(syllabusId),
        blueprint_id: selectedBlueprint.id,
        difficulty_distribution: selectedBlueprint.difficulty_distribution,
        unit_weightage: selectedBlueprint.unit_weightage || [],
        chapter_weightage: selectedBlueprint.chapter_weightage || [],
        sections: (selectedBlueprint.sections || []).map((s) => ({
          section_name: s.section_name,
          question_type: s.question_type,
          num_questions: s.num_questions,
          marks_per_question: s.marks_per_question,
          allow_internal_or: Boolean(s.allow_internal_or),
          allow_duplicates: Boolean(s.allow_duplicates),
        })),
      });
      onCreated(created.id);
    } catch (err) {
      setError(err.message || "Gemini AI question generation failed.");
    } finally {
      setGenerating(false);
    }
  }

  return (
    <div className="card" style={{ marginBottom: 20 }}>
      <div className="card-header">
        <h2>Option 2: Generate Using Uploaded Syllabus (Gemini AI)</h2>
        <Link to="/teacher/blueprints" className="btn btn-secondary btn-sm">
          Open Blueprint Management
        </Link>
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
        {error && (
          <div
            className="alert alert-error"
            style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10 }}
          >
            <span>{error}</span>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={generating}
              onClick={(e) => {
                if (syllabusId && selectedBlueprint) {
                  handleGenerate(e);
                } else {
                  loadOptions();
                }
              }}
            >
              {syllabusId && selectedBlueprint ? "Retry Generation" : "Retry"}
            </button>
          </div>
        )}

        <p style={{ fontSize: 13, color: "#475569" }}>
          Class 10 uses common subjects directly. Class 12 dynamically loads only
          active academic groups and subjects configured by your School Admin.
        </p>

        <form onSubmit={handleGenerate}>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))",
              gap: 12,
              marginBottom: 12,
            }}
          >
            <ClassGroupSubjectFields
              className={className}
              groupId={groupId}
              subject={subject}
              subjectId={subjectId}
              groups={schoolGroups}
              groupsLoading={loadingMeta}
              onClassChange={(nextClass) => {
                setClassName(nextClass);
                setGroupId("");
                setSubjectId("");
                setSubject(nextClass === "Class 10" ? "Mathematics" : "");
                setSyllabusId("");
                setSelectedBlueprint(null);
              }}
              onGroupChange={(chosen) => {
                setGroupId(chosen ? String(chosen.id) : "");
                setSubjectId("");
                setSubject("");
                setSyllabusId("");
                setSelectedBlueprint(null);
              }}
              onSubjectChange={({ name, id }) => {
                setSubject(name);
                setSubjectId(id ? String(id) : "");
                setSyllabusId("");
                setSelectedBlueprint(null);
              }}
            />

            <div className="form-group">
              <label>Academic Year</label>
              <select
                className="form-control"
                value={academicYear}
                onChange={(e) => setAcademicYear(e.target.value)}
              >
                {YEARS.map((y) => (
                  <option key={y} value={y}>
                    {y}
                  </option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label>Examination Date (optional)</label>
              <input
                type="date"
                className="form-control"
                value={examDate}
                onChange={(e) => setExamDate(e.target.value)}
              />
            </div>
          </div>

          <div className="form-group" style={{ marginBottom: 14 }}>
            <label>Select Existing Syllabus *</label>
            {isClass12 && !groupId ? (
              <div style={{ fontSize: 13, color: "#64748b" }}>
                Select a Class 12 group and subject to see matching syllabuses.
              </div>
            ) : !subject ? (
              <div style={{ fontSize: 13, color: "#64748b" }}>
                Select a subject to see matching syllabuses.
              </div>
            ) : matchingSyllabuses.length === 0 ? (
              <div className="alert alert-error" style={{ marginTop: 4 }}>
                No uploaded syllabus found for {className}
                {isClass12 ? " (selected group)" : ""} — {subject}.{" "}
                <Link to="/teacher/syllabus" style={{ fontWeight: 700, textDecoration: "underline" }}>
                  Upload a syllabus in Syllabus Management →
                </Link>
              </div>
            ) : (
              <select
                className="form-control"
                required
                value={syllabusId}
                onChange={(e) => setSyllabusId(e.target.value)}
              >
                <option value="">-- Select uploaded syllabus --</option>
                {matchingSyllabuses.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.title} ({s.unit_count} units, {s.chapter_count} chapters)
                  </option>
                ))}
              </select>
            )}
          </div>

          <div style={{ marginBottom: 16 }}>
            <SavedBlueprintPicker
              className={className}
              groupId={groupId}
              subject={subject}
              blueprints={blueprints}
              selectedBlueprintId={selectedBlueprint?.id || ""}
              onSelectBlueprint={handleSelectBlueprint}
              loading={loadingMeta}
            />
          </div>

          <div className="form-group" style={{ maxWidth: 420 }}>
            <label>Examination Title (defaults to Blueprint Exam Name)</label>
            <input
              type="text"
              className="form-control"
              value={examName}
              onChange={(e) => setExamName(e.target.value)}
              placeholder={selectedBlueprint?.exam_name || "e.g. Quarterly Examination"}
            />
          </div>

          <div style={{ marginTop: 14 }}>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={generating || !selectedBlueprint || !syllabusId || !aiStatus?.configured}
            >
              {generating
                ? "Generating Paper Using Gemini AI..."
                : selectedBlueprint
                ? `Generate ${selectedBlueprint.max_marks}-Mark Paper Using Gemini AI`
                : "Generate Question Paper Using Gemini AI"}
            </button>
            {generating && (
              <div style={{ fontSize: 12.5, color: "#475569", marginTop: 8 }}>
                Contacting Google Gemini AI with your selected syllabus and
                blueprint. This usually takes 10–30 seconds — please wait...
              </div>
            )}
          </div>
        </form>
      </div>
    </div>
  );
}

export function ManualFromBlueprintPanel({ initialBlueprintId, onCreated }) {
  const [blueprints, setBlueprints] = useState([]);
  const [schoolGroups, setSchoolGroups] = useState([]);
  const [loadingMeta, setLoadingMeta] = useState(true);
  const [className, setClassName] = useState("Class 10");
  const [groupId, setGroupId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [subject, setSubject] = useState("Mathematics");
  const [examName, setExamName] = useState("");
  const [selectedBlueprint, setSelectedBlueprint] = useState(null);
  const [sectionQuestions, setSectionQuestions] = useState([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setLoadingMeta(true);
    Promise.all([
      fetchBlueprints(),
      fetchSchoolGroups({ class_name: "Class 12", active_only: true }).catch(() => []),
    ])
      .then(([bps, grps]) => {
        setBlueprints(bps || []);
        setSchoolGroups(grps || []);
        if (initialBlueprintId) {
          const bp = (bps || []).find(
            (b) => String(b.id) === String(initialBlueprintId)
          );
          if (bp) {
            setClassName(bp.class_name);
            setGroupId(bp.group_id ? String(bp.group_id) : "");
            setSubjectId(bp.subject_id ? String(bp.subject_id) : "");
            setSubject(bp.subject);
            applyBp(bp);
          }
        }
      })
      .catch(() => {})
      .finally(() => setLoadingMeta(false));
  }, [initialBlueprintId]);

  function applyBp(bp) {
    setSelectedBlueprint(bp);
    if (!bp) {
      setSectionQuestions([]);
      return;
    }
    setExamName(bp.exam_name || "");
    setSectionQuestions(
      (bp.sections || []).map((s) => ({
        ...s,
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
    if (!selectedBlueprint) {
      setError(`Please select a saved blueprint for ${className} — ${subject}.`);
      return;
    }
    setError("");
    setSaving(true);
    try {
      const created = await createGeneratedPaper({
        board_name:
          selectedBlueprint.board_name ||
          "Tamil Nadu State Board (Samacheer Kalvi)",
        class_name: className,
        group_id: className === "Class 12" && groupId ? Number(groupId) : null,
        subject_id: className === "Class 12" && subjectId ? Number(subjectId) : null,
        medium: selectedBlueprint.medium || "English",
        subject,
        academic_year: selectedBlueprint.academic_year,
        exam_name: examName.trim() || selectedBlueprint.exam_name,
        duration: selectedBlueprint.duration,
        max_marks: selectedBlueprint.max_marks,
        instructions: selectedBlueprint.instructions || "",
        generation_mode: "manual",
        blueprint_id: selectedBlueprint.id,
        sections: sectionQuestions.map((s) => ({
          section_name: s.section_name,
          question_type: s.question_type,
          num_questions: s.num_questions,
          marks_per_question: s.marks_per_question,
          allow_internal_or: Boolean(s.allow_internal_or),
          allow_duplicates: Boolean(s.allow_duplicates),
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
      });
      onCreated(created.id);
    } catch (err) {
      setError(err.message || "Failed to save manual question paper.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="card" style={{ marginBottom: 20 }}>
      <div className="card-header">
        <h2>Manual: Create From Scratch (Using Saved Blueprint)</h2>
        <Link to="/teacher/blueprints" className="btn btn-secondary btn-sm">
          Open Blueprint Management
        </Link>
      </div>
      <div className="card-body">
        {error && <div className="alert alert-error">{error}</div>}
        <form onSubmit={handleSave}>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
              gap: 12,
              marginBottom: 12,
            }}
          >
            <ClassGroupSubjectFields
              className={className}
              groupId={groupId}
              subject={subject}
              subjectId={subjectId}
              groups={schoolGroups}
              groupsLoading={loadingMeta}
              onClassChange={(nextClass) => {
                setClassName(nextClass);
                setGroupId("");
                setSubjectId("");
                setSubject(nextClass === "Class 10" ? "Mathematics" : "");
                applyBp(null);
              }}
              onGroupChange={(chosen) => {
                setGroupId(chosen ? String(chosen.id) : "");
                setSubjectId("");
                setSubject("");
                applyBp(null);
              }}
              onSubjectChange={({ name, id }) => {
                setSubject(name);
                setSubjectId(id ? String(id) : "");
                applyBp(null);
              }}
            />
            <div className="form-group">
              <label>Exam Title</label>
              <input
                className="form-control"
                value={examName}
                onChange={(e) => setExamName(e.target.value)}
                placeholder={selectedBlueprint?.exam_name || "Examination name"}
              />
            </div>
          </div>

          <SavedBlueprintPicker
            className={className}
            groupId={groupId}
            subject={subject}
            blueprints={blueprints}
            selectedBlueprintId={selectedBlueprint?.id || ""}
            onSelectBlueprint={applyBp}
            loading={loadingMeta}
          />

          {selectedBlueprint && (
            <div style={{ marginTop: 18 }}>
              {sectionQuestions.map((sec, sIdx) => (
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
                  <h4 style={{ marginTop: 0 }}>
                    {sec.section_name} — {sec.question_type} ({sec.num_questions} ×{" "}
                    {sec.marks_per_question} = {sec.section_total_marks} Marks)
                  </h4>
                  {sec.custom_questions.map((q, qIdx) => (
                    <div
                      key={qIdx}
                      style={{
                        borderTop: "1px dashed #cbd5e1",
                        paddingTop: 8,
                        marginTop: 8,
                      }}
                    >
                      <div style={{ display: "grid", gridTemplateColumns: "1fr 120px", gap: 8 }}>
                        <textarea
                          className="form-control"
                          rows={2}
                          placeholder={`Q${qIdx + 1} (${sec.marks_per_question} Marks)...`}
                          value={q.question_text}
                          onChange={(e) =>
                            setSectionQuestions((prev) =>
                              prev.map((s, si) =>
                                si !== sIdx
                                  ? s
                                  : {
                                      ...s,
                                      custom_questions: s.custom_questions.map(
                                        (item, qi) =>
                                          qi === qIdx
                                            ? { ...item, question_text: e.target.value }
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
                            setSectionQuestions((prev) =>
                              prev.map((s, si) =>
                                si !== sIdx
                                  ? s
                                  : {
                                      ...s,
                                      custom_questions: s.custom_questions.map(
                                        (item, qi) =>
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
                      </div>
                      {sec.allow_internal_or && (
                        <input
                          className="form-control"
                          style={{ marginTop: 6 }}
                          placeholder="Optional OR alternative question (counted once)"
                          value={q.or_alternative_text}
                          onChange={(e) =>
                            setSectionQuestions((prev) =>
                              prev.map((s, si) =>
                                si !== sIdx
                                  ? s
                                  : {
                                      ...s,
                                      custom_questions: s.custom_questions.map(
                                        (item, qi) =>
                                          qi === qIdx
                                            ? {
                                                ...item,
                                                or_alternative_text: e.target.value,
                                              }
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
                </div>
              ))}

              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? "Saving Draft..." : "Save Draft & Preview Paper"}
              </button>
            </div>
          )}
        </form>
      </div>
    </div>
  );
}
