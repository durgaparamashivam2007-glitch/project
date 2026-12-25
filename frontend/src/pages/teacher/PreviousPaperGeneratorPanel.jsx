import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import ClassGroupSubjectFields from "../../components/ClassGroupSubjectFields";
import { SavedBlueprintPicker } from "./SavedBlueprintSelector";
import {
  fetchAIStatus,
  fetchBlueprints,
  fetchPapers,
  fetchSchoolGroups,
  fetchSyllabuses,
  generateFromPreviousPapers,
} from "../../services/api";

const BOARD_NAME = "Tamil Nadu State Board (Samacheer Kalvi)";
const ACADEMIC_YEARS = ["2024-2025", "2025-2026", "2026-2027"];

export default function PreviousPaperGeneratorPanel({
  initialBlueprintId = "",
  onCreated,
}) {
  const [aiStatus, setAiStatus] = useState(null);
  const [groups, setGroups] = useState([]);
  const [syllabuses, setSyllabuses] = useState([]);
  const [blueprints, setBlueprints] = useState([]);
  const [previousPapers, setPreviousPapers] = useState([]);
  const [loadingPapers, setLoadingPapers] = useState(false);

  const [className, setClassName] = useState("Class 10");
  const [groupId, setGroupId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [subject, setSubject] = useState("Mathematics");
  const [medium, setMedium] = useState("English");
  const [yearFilter, setYearFilter] = useState("");
  const [academicYear, setAcademicYear] = useState("2025-2026");
  const [examName, setExamName] = useState("Model Examination");
  const [examDate, setExamDate] = useState("");

  const [selectedPrevIds, setSelectedPrevIds] = useState([]);
  const [syllabusId, setSyllabusId] = useState("");
  const [selectedBlueprint, setSelectedBlueprint] = useState(null);

  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchAIStatus().catch(() => null),
      fetchSchoolGroups({ class_name: "Class 12", active_only: true }).catch(() => []),
      fetchSyllabuses().catch(() => []),
      fetchBlueprints().catch(() => []),
    ]).then(([ai, grps, syls, bps]) => {
      if (!active) return;
      setAiStatus(ai);
      setGroups(grps || []);
      setSyllabuses(syls || []);
      setBlueprints(bps || []);
      if (initialBlueprintId && bps?.length) {
        const bp = bps.find((b) => String(b.id) === String(initialBlueprintId));
        if (bp) {
          setClassName(bp.class_name);
          setGroupId(bp.group_id ? String(bp.group_id) : "");
          setSubjectId(bp.subject_id ? String(bp.subject_id) : "");
          setSubject(bp.subject);
          setMedium(bp.medium || "English");
          setAcademicYear(bp.academic_year || "2025-2026");
          setExamName(bp.exam_name || "Model Examination");
          setSelectedBlueprint(bp);
        }
      }
    });
    return () => {
      active = false;
    };
  }, [initialBlueprintId]);

  const loadMatchingPapers = useCallback(async () => {
    if (!className || !subject || (className === "Class 12" && !groupId)) {
      setPreviousPapers([]);
      return;
    }
    setLoadingPapers(true);
    try {
      const filters = {
        class_name: className,
        subject,
        medium,
      };
      if (className === "Class 12" && groupId) filters.group_id = groupId;
      if (yearFilter) filters.academic_year = yearFilter;
      const res = await fetchPapers(filters);
      const items = res?.items || [];
      setPreviousPapers(items);
      // Drop any selected paper IDs no longer in the matching class/group/subject list
      setSelectedPrevIds((prev) =>
        prev.filter((id) => items.some((item) => item.id === id))
      );
    } catch (err) {
      setError(err.message || "Failed to load matching previous question papers.");
      setPreviousPapers([]);
    } finally {
      setLoadingPapers(false);
    }
  }, [className, groupId, subject, medium, yearFilter]);

  useEffect(() => {
    loadMatchingPapers();
  }, [loadMatchingPapers]);

  const matchingSyllabuses = useMemo(() => {
    return syllabuses.filter((s) => {
      if (s.class_name !== className) return false;
      if (subject && s.subject.toLowerCase() !== subject.toLowerCase()) return false;
      if (className === "Class 12" && groupId && s.group_id && String(s.group_id) !== String(groupId)) {
        return false;
      }
      return true;
    });
  }, [syllabuses, className, groupId, subject]);

  function togglePaper(id) {
    setSelectedPrevIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  }

  async function handleGenerate(e) {
    e.preventDefault();
    setError("");
    if (className === "Class 12" && !groupId) {
      setError("Please select a Class 12 academic group.");
      return;
    }
    if (!subject) {
      setError("Please select a subject.");
      return;
    }
    if (selectedPrevIds.length === 0) {
      setError("Please select at least one previously uploaded question paper.");
      return;
    }
    if (!syllabusId) {
      setError("Please select a saved syllabus for academic content.");
      return;
    }
    if (!selectedBlueprint) {
      setError("Please select a saved blueprint for paper structure and marks.");
      return;
    }
    if (!examName.trim()) {
      setError("Examination name is required.");
      return;
    }

    setGenerating(true);
    try {
      const created = await generateFromPreviousPapers({
        board_name: BOARD_NAME,
        class_name: className,
        group_id: className === "Class 12" && groupId ? Number(groupId) : null,
        subject_id: className === "Class 12" && subjectId ? Number(subjectId) : null,
        medium,
        subject,
        exam_name: examName.trim(),
        paper_heading: examName.trim().toUpperCase(),
        academic_year: academicYear,
        exam_date: examDate || null,
        duration: selectedBlueprint.duration || "3 Hours",
        max_marks: Number(selectedBlueprint.max_marks),
        instructions: selectedBlueprint.instructions || null,
        syllabus_id: Number(syllabusId),
        blueprint_id: Number(selectedBlueprint.id),
        previous_paper_ids: selectedPrevIds,
      });
      onCreated(created.id);
    } catch (err) {
      setError(err.message || "Failed to generate paper from previous papers.");
    } finally {
      setGenerating(false);
    }
  }

  return (
    <div className="card" style={{ marginBottom: 20 }}>
      <div className="card-header">
        <h2>Option 1: Previous Question Paper-Based Generation (AI)</h2>
        <Link to="/teacher/upload" className="btn btn-secondary btn-sm">
          Upload Previous Paper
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
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}

        <p style={{ fontSize: 13, color: "#475569", marginTop: 0 }}>
          Select one or more previously uploaded papers matching your class,
          group (for Class 12), and subject. Gemini AI analyzes their exam
          patterns and generates a <strong>completely new</strong> question
          paper strictly grounded in your selected syllabus and saved blueprint.
          Previous questions are never copied verbatim.
        </p>

        <form onSubmit={handleGenerate}>
          <div className="form-grid" style={{ marginBottom: 14 }}>
            <ClassGroupSubjectFields
              className={className}
              groupId={groupId}
              subject={subject}
              subjectId={subjectId}
              groups={groups}
              onClassChange={(nextClass) => {
                setClassName(nextClass);
                setGroupId("");
                setSubjectId("");
                setSubject(nextClass === "Class 10" ? "Mathematics" : "");
                setSelectedPrevIds([]);
                setSyllabusId("");
                setSelectedBlueprint(null);
              }}
              onGroupChange={(chosen) => {
                setGroupId(chosen ? String(chosen.id) : "");
                setSubjectId("");
                setSubject("");
                setSelectedPrevIds([]);
                setSyllabusId("");
                setSelectedBlueprint(null);
              }}
              onSubjectChange={({ name, id }) => {
                setSubject(name);
                setSubjectId(id ? String(id) : "");
                setSelectedPrevIds([]);
                setSyllabusId("");
                setSelectedBlueprint(null);
              }}
            />

            <div className="form-group">
              <label>Medium Filter</label>
              <select
                className="form-control"
                value={medium}
                onChange={(e) => setMedium(e.target.value)}
              >
                <option value="English">English</option>
              </select>
            </div>

            <div className="form-group">
              <label>Filter Previous Papers by Year</label>
              <select
                className="form-control"
                value={yearFilter}
                onChange={(e) => setYearFilter(e.target.value)}
              >
                <option value="">All Academic Years</option>
                {ACADEMIC_YEARS.map((y) => (
                  <option key={y} value={y}>
                    {y}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Step 1: Select Previous Uploaded Papers */}
          <div
            style={{
              border: "1px solid #cbd5e1",
              borderRadius: 10,
              padding: 14,
              marginBottom: 16,
              background: "#f8fafc",
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                marginBottom: 10,
                flexWrap: "wrap",
                gap: 8,
              }}
            >
              <strong>
                1. Select Previous Question Papers ({selectedPrevIds.length} selected)
              </strong>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={loadMatchingPapers}
                disabled={loadingPapers}
              >
                Refresh Papers
              </button>
            </div>

            {loadingPapers ? (
              <div className="empty-state" style={{ padding: 16 }}>
                <div className="spinner" style={{ margin: "0 auto 8px" }} />
                <p>Loading matching previous question papers...</p>
              </div>
            ) : previousPapers.length === 0 ? (
              <div className="empty-state" style={{ padding: 16 }}>
                <p style={{ margin: 0 }}>
                  No previously uploaded papers match{" "}
                  <strong>
                    {className}
                    {subject ? ` - ${subject}` : ""}
                  </strong>
                  .{" "}
                  <Link to="/teacher/upload" style={{ textDecoration: "underline" }}>
                    Upload a previous paper
                  </Link>{" "}
                  first.
                </p>
              </div>
            ) : (
              <div style={{ display: "grid", gap: 8, maxHeight: 280, overflowY: "auto" }}>
                {previousPapers.map((p) => {
                  const checked = selectedPrevIds.includes(p.id);
                  return (
                    <label
                      key={p.id}
                      style={{
                        display: "flex",
                        gap: 10,
                        alignItems: "flex-start",
                        padding: 10,
                        borderRadius: 8,
                        border: `1px solid ${checked ? "#2563eb" : "#e2e8f0"}`,
                        background: checked ? "#eff6ff" : "#ffffff",
                        cursor: "pointer",
                      }}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => togglePaper(p.id)}
                        style={{ marginTop: 3 }}
                      />
                      <div style={{ flex: 1 }}>
                        <div style={{ fontWeight: 600, fontSize: 13.5 }}>
                          {p.original_filename}
                        </div>
                        <div style={{ fontSize: 12, color: "#475569" }}>
                          {p.class_name}
                          {p.group_name ? ` (${p.group_name})` : ""} • {p.subject} •{" "}
                          {p.examination_type} ({p.academic_year}) • Status:{" "}
                          <strong>{p.status}</strong> •{" "}
                          {p.extracted_question_count || 0} extracted Q(s)
                        </div>
                      </div>
                    </label>
                  );
                })}
              </div>
            )}
          </div>

          {/* Step 2: Select Saved Syllabus & Exam Info */}
          <div className="form-grid" style={{ marginBottom: 14 }}>
            <div className="form-group">
              <label>2. Select Saved Syllabus (Content Source) *</label>
              <select
                className="form-control"
                required
                value={syllabusId}
                onChange={(e) => setSyllabusId(e.target.value)}
              >
                <option value="">-- Select matching syllabus --</option>
                {matchingSyllabuses.map((s) => (
                  <option key={s.id} value={String(s.id)}>
                    {s.title} ({s.unit_count} units, {s.chapter_count} chapters)
                  </option>
                ))}
              </select>
              {matchingSyllabuses.length === 0 && (
                <div style={{ fontSize: 12, color: "#64748b", marginTop: 4 }}>
                  No matching syllabus uploaded yet.{" "}
                  <Link to="/teacher/syllabus">Upload syllabus →</Link>
                </div>
              )}
            </div>

            <div className="form-group">
              <label>New Examination Name *</label>
              <input
                type="text"
                className="form-control"
                required
                value={examName}
                onChange={(e) => setExamName(e.target.value)}
                placeholder="e.g. Revision Model Exam 2026"
              />
            </div>

            <div className="form-group">
              <label>Academic Year</label>
              <select
                className="form-control"
                value={academicYear}
                onChange={(e) => setAcademicYear(e.target.value)}
              >
                {ACADEMIC_YEARS.map((y) => (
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

          {/* Step 3: Select Saved Blueprint */}
          <div style={{ marginBottom: 16 }}>
            <label style={{ fontWeight: 700, display: "block", marginBottom: 6 }}>
              3. Select Saved Blueprint (Master Structure &amp; Marks) *
            </label>
            <SavedBlueprintPicker
              className={className}
              groupId={groupId}
              subject={subject}
              blueprints={blueprints}
              selectedBlueprintId={selectedBlueprint?.id || ""}
              onSelectBlueprint={setSelectedBlueprint}
            />
          </div>

          <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={generating || !aiStatus?.configured}
            >
              {generating
                ? "Analyzing Patterns & Generating New Paper..."
                : "Generate New Question Paper (Gemini AI)"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
