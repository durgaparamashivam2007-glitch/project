import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import ClassGroupSubjectFields from "../../components/ClassGroupSubjectFields";
import { formatDateTime } from "../../components/PaperDetailsModal";
import { useAuth } from "../../context/AuthContext";
import { CustomPaperPreviewEditor } from "./CustomPaperModes";
import PreviousPaperGeneratorPanel from "./PreviousPaperGeneratorPanel";
import {
  AISyllabusFromBlueprintPanel,
  ManualFromBlueprintPanel,
  SavedBlueprintPicker,
} from "./SavedBlueprintSelector";
import {
  createGeneratedPaper,
  deleteGeneratedPaper,
  downloadGeneratedPaperExport,
  downloadGeneratedPaperImages,
  fetchBlueprints,
  fetchGeneratedPaperDetail,
  fetchGeneratedPapers,
  fetchQuestionBank,
  fetchQuestionBankFilters,
  fetchSchoolGroups,
  submitPaperToHod,
  updateGeneratedPaper,
} from "../../services/api";

const BOARD_NAME = "Tamil Nadu State Board (Samacheer Kalvi)";
const CLASSES = ["Class 10", "Class 12"];
const SUBJECTS = ["Mathematics", "Science", "Social Science", "English"];
const ACADEMIC_YEARS = ["2024-2025", "2025-2026", "2026-2027"];
const QUESTION_TYPES = [
  "MCQ",
  "Very Short Answer",
  "Short Answer",
  "Long Answer",
];
const DIFFICULTIES = ["Easy", "Medium", "Hard"];
const DEFAULT_INSTRUCTIONS =
  "1. Read all questions carefully before answering.\n" +
  "2. Write neatly and show all necessary steps for problem questions.\n" +
  "3. Internal OR choices carry marks once; attempt only one option where OR is given.";

function makeSectionId() {
  return `sec-${Math.random().toString(36).slice(2, 9)}`;
}

function GeneratedPaperPreview({ paperId }) {
  const navigate = useNavigate();
  const [paper, setPaper] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [saving, setSaving] = useState(false);
  const [exporting, setExporting] = useState("");

  const [schoolHeading, setSchoolHeading] = useState("");
  const [paperHeading, setPaperHeading] = useState("");
  const [instructions, setInstructions] = useState("");
  const [sectionsState, setSectionsState] = useState([]);

  const loadPaper = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await fetchGeneratedPaperDetail(paperId);
      setPaper(data);
      setSchoolHeading(data.school_name_heading);
      setPaperHeading(data.paper_heading);
      setInstructions(data.instructions || DEFAULT_INSTRUCTIONS);
      setSectionsState(data.sections || []);
    } catch (err) {
      setError(err.message || "Failed to load generated question paper.");
    } finally {
      setLoading(false);
    }
  }, [paperId]);

  useEffect(() => {
    loadPaper();
  }, [loadPaper]);

  async function persistChanges(updatedSections, successMsg) {
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const payload = {
        school_name_heading: schoolHeading.trim(),
        paper_heading: paperHeading.trim(),
        instructions: instructions.trim(),
        sections: (updatedSections || sectionsState).map((sec) => ({
          section_name: sec.section_name,
          question_type: sec.question_type,
          num_questions: sec.num_questions,
          marks_per_question: sec.marks_per_question,
          allow_internal_or: sec.allow_internal_or,
          allow_duplicates: sec.allow_duplicates,
          items: sec.items.map((item) => ({
            question_id: item.question.id,
            or_question_id: item.or_question ? item.or_question.id : null,
          })),
        })),
      };
      const updated = await updateGeneratedPaper(paperId, payload);
      setPaper(updated);
      setSectionsState(updated.sections || []);
      setSuccess(successMsg || "Changes saved and marks re-validated.");
    } catch (err) {
      setError(err.message || "Failed to save changes.");
    } finally {
      setSaving(false);
    }
  }

  function handleMoveItem(secIndex, itemIndex, direction) {
    const next = sectionsState.map((sec, idx) => {
      if (idx !== secIndex) return sec;
      const items = [...sec.items];
      const target = itemIndex + direction;
      if (target < 0 || target >= items.length) return sec;
      const [moved] = items.splice(itemIndex, 1);
      items.splice(target, 0, moved);
      return { ...sec, items };
    });
    setSectionsState(next);
    persistChanges(next, "Question order updated and saved.");
  }

  function handleRemoveItem(secIndex, itemIndex) {
    const next = sectionsState.map((sec, idx) => {
      if (idx !== secIndex) return sec;
      return {
        ...sec,
        items: sec.items.filter((_, i) => i !== itemIndex),
      };
    });
    setSectionsState(next);
    persistChanges(next, "Question removed. Check marks validation before export.");
  }

  async function handleExport(format) {
    setError("");
    setSuccess("");
    setExporting(format);
    try {
      const safeName = `${paper.class_name}_${paper.subject}_${paper.exam_name}`
        .replace(/\s+/g, "_")
        .replace(/[^A-Za-z0-9._-]/g, "");
      if (format === "png" || format === "jpg") {
        await downloadGeneratedPaperImages(paper.id, format);
        setSuccess(`Exported ${format.toUpperCase()} image(s) successfully.`);
      } else {
        await downloadGeneratedPaperExport(
          paper.id,
          format,
          `${safeName}.${format}`
        );
        setSuccess(`Exported ${format.toUpperCase()} successfully.`);
      }
    } catch (err) {
      setError(err.message || `Failed to export ${format.toUpperCase()}.`);
    } finally {
      setExporting("");
    }
  }

  async function handleSubmitToHod() {
    if (!paper) return;
    if (
      !window.confirm(
        `Submit "${paperHeading}" to your HOD for approval?\n\nOnce submitted, editing will be locked unless the HOD returns it for correction.`
      )
    ) {
      return;
    }
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const updated = await submitPaperToHod(paper.id);
      setPaper(updated);
      setSuccess("Question paper submitted to HOD for approval.");
    } catch (err) {
      setError(err.message || "Failed to submit paper to HOD.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="empty-state">
        <div className="spinner" style={{ margin: "0 auto 10px" }} />
        <p>Loading generated question paper preview...</p>
      </div>
    );
  }

  if (!paper) {
    return (
      <div>
        <div className="alert alert-error">{error || "Paper not found."}</div>
        <Link to="/teacher/create-paper" className="btn btn-secondary">
          Back to Create Question Paper
        </Link>
      </div>
    );
  }

  if (
    paper.generation_mode === "ai_syllabus" ||
    paper.generation_mode === "manual" ||
    paper.generation_mode === "previous_papers"
  ) {
    return (
      <CustomPaperPreviewEditor
        paper={paper}
        onUpdated={(updated) => setPaper(updated)}
      />
    );
  }

  const validation = paper.validation || { valid: false, errors: [] };
  const paperStatus = paper.paper_status || "Draft";
  const isLocked =
    paperStatus === "Pending HOD Approval" || paperStatus === "Approved";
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
            Question Paper Preview &amp; Export{" "}
            <span className={statusBadgeClass} style={{ marginLeft: 8, verticalAlign: "middle" }}>
              {paperStatus}
            </span>
          </h1>
          <p>
            Review layout, edit headings, reorder or remove questions, submit to
            HOD for approval, and download approved papers in PDF, DOCX, PNG, or JPG.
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
          {!isLocked && (
            <button
              type="button"
              className="btn btn-primary"
              disabled={saving || !validation.valid}
              onClick={handleSubmitToHod}
            >
              Submit to HOD for Approval
            </button>
          )}
          <button
            type="button"
            className="btn btn-primary"
            disabled={!validation.valid || Boolean(exporting)}
            title={
              validation.valid
                ? "Export as ReportLab PDF"
                : "Fix marks validation errors before exporting PDF"
            }
            onClick={() => handleExport("pdf")}
          >
            {exporting === "pdf"
              ? "Generating PDF..."
              : paperStatus === "Approved"
              ? "Download Approved PDF"
              : "Export PDF"}
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={!validation.valid || Boolean(exporting)}
            onClick={() => handleExport("docx")}
          >
            {exporting === "docx" ? "Generating..." : "DOCX"}
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={!validation.valid || Boolean(exporting)}
            onClick={() => handleExport("png")}
          >
            PNG
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={!validation.valid || Boolean(exporting)}
            onClick={() => handleExport("jpg")}
          >
            JPG
          </button>
        </div>
      </div>

      {isLocked && (
        <div className="alert alert-info" role="status">
          <strong>Editing Locked ({paperStatus}):</strong>{" "}
          {paperStatus === "Approved"
            ? "This paper has been approved by the HOD and is preserved unchanged. You can download it in PDF, DOCX, PNG, or JPG format."
            : "This paper is awaiting HOD review and cannot be edited unless the HOD returns it for correction."}
        </div>
      )}

      {paper.hod_comment && (
        <div
          className={`alert ${
            paperStatus === "Approved" ? "alert-success" : "alert-error"
          }`}
          role="status"
        >
          <strong>HOD Feedback ({paperStatus}):</strong> {paper.hod_comment}
        </div>
      )}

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

      {/* Strict Marks Validation Status */}
      <div
        className={`alert ${validation.valid ? "alert-success" : "alert-error"}`}
        role="status"
      >
        <div style={{ fontWeight: 700, marginBottom: 4 }}>
          {validation.valid
            ? `Marks Validation Passed: ${validation.selected_total_marks} / ${validation.max_marks} Marks (OR alternatives counted once)`
            : `Marks Validation Failed — Export Blocked (${validation.selected_total_marks} / ${validation.max_marks} Marks)`}
        </div>
        {!validation.valid && validation.errors?.length > 0 && (
          <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>
            {validation.errors.map((errMsg, i) => (
              <li key={i}>{errMsg}</li>
            ))}
          </ul>
        )}
      </div>

      {/* Editable Heading & Instructions */}
      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <h2>Edit Paper Heading &amp; Instructions</h2>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            disabled={saving || isLocked}
            onClick={() => persistChanges(sectionsState, "Draft heading & instructions saved.")}
          >
            {saving ? "Saving..." : "Save as Draft"}
          </button>
        </div>
        <div className="card-body">
          <div className="form-grid">
            <div className="form-group">
              <label>School Name Heading</label>
              <input
                type="text"
                className="form-control"
                value={schoolHeading}
                disabled={isLocked}
                onChange={(e) => setSchoolHeading(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label>Paper Heading</label>
              <input
                type="text"
                className="form-control"
                value={paperHeading}
                disabled={isLocked}
                onChange={(e) => setPaperHeading(e.target.value)}
              />
            </div>
          </div>
          <div className="form-group" style={{ marginBottom: 0 }}>
            <label>General Instructions</label>
            <textarea
              className="form-control"
              rows={3}
              value={instructions}
              disabled={isLocked}
              onChange={(e) => setInstructions(e.target.value)}
            />
          </div>
        </div>
      </div>

      {/* Formatted A4 Examination Paper Preview */}
      <div className="paper-preview-sheet">
        <h2 className="preview-school-name">{schoolHeading}</h2>
        <div className="preview-board-name">{paper.board_name}</div>
        <div className="preview-exam-heading">
          {paperHeading} ({paper.academic_year})
        </div>

        <div className="preview-meta-box">
          <div>
            <strong>Class:</strong> {paper.class_name} ({paper.medium})
          </div>
          <div style={{ textAlign: "right" }}>
            <strong>Duration:</strong> {paper.duration}
          </div>
          <div>
            <strong>Subject:</strong> {paper.subject}
          </div>
          <div style={{ textAlign: "right" }}>
            <strong>Maximum Marks:</strong> {paper.max_marks}
          </div>
          <div>
            <strong>Examination:</strong> {paper.exam_name}
          </div>
          <div style={{ textAlign: "right" }}>
            {paper.exam_date && (
              <>
                <strong>Date:</strong> {paper.exam_date}
              </>
            )}
          </div>
        </div>

        {instructions && (
          <div style={{ fontSize: 12.5, marginBottom: 12, whiteSpace: "pre-wrap" }}>
            <strong>General Instructions:</strong>
            <div>{instructions}</div>
          </div>
        )}

        <hr style={{ border: 0, borderTop: "1.5px solid #0f2942", margin: "12px 0" }} />

        {sectionsState.map((sec, sIdx) => (
          <div key={sec.id || sIdx}>
            <div className="preview-section-banner">
              <span>
                {sec.section_name} — {sec.question_type}
              </span>
              <span>
                {sec.num_questions} × {sec.marks_per_question} ={" "}
                {sec.section_total_marks} Marks
              </span>
            </div>

            {sec.items.length === 0 ? (
              <div style={{ fontSize: 13, color: "var(--danger)", padding: "6px 0" }}>
                No questions in this section.
              </div>
            ) : (
              sec.items.map((item, iIdx) => (
                <div
                  key={`${item.id}-${iIdx}`}
                  style={{
                    borderBottom: "1px dashed #e2e8f0",
                    paddingBottom: 10,
                    marginBottom: 10,
                  }}
                >
                  <div className="preview-question-row">
                    <div>
                      <strong>{item.sequential_number}. </strong>
                      <span>{item.question?.question_text}</span>
                      {item.question?.options?.length > 0 && (
                        <div className="mcq-options-grid" style={{ marginTop: 6 }}>
                          {item.question.options.map((opt, idx) => (
                            <div key={idx} style={{ fontSize: 13 }}>
                              <strong>{opt.label}</strong> {opt.text}
                            </div>
                          ))}
                        </div>
                      )}
                      {item.question?.subquestions?.length > 0 && (
                        <div style={{ paddingLeft: 18, marginTop: 4, fontSize: 13 }}>
                          {item.question.subquestions.map((sub, idx) => (
                            <div key={idx}>
                              <strong>{sub.label}</strong> {sub.text}
                            </div>
                          ))}
                        </div>
                      )}
                      {item.question?.has_or_alternative &&
                        item.question?.or_alternative_text && (
                          <div style={{ paddingLeft: 18, marginTop: 4, fontSize: 13 }}>
                            <strong>(OR)</strong> {item.question.or_alternative_text}
                          </div>
                        )}
                      {item.or_question && (
                        <div className="or-alternative-box" style={{ marginTop: 6 }}>
                          <span className="or-divider-label">OR</span>
                          <div>
                            <strong>{item.sequential_number}(b). </strong>
                            {item.or_question.question_text}
                          </div>
                        </div>
                      )}
                    </div>
                    <div className="preview-question-marks">[{item.marks}]</div>
                  </div>

                  {!isLocked && (
                    <div className="table-actions">
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        disabled={saving || iIdx === 0}
                        onClick={() => handleMoveItem(sIdx, iIdx, -1)}
                      >
                        Move Up
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        disabled={saving || iIdx === sec.items.length - 1}
                        onClick={() => handleMoveItem(sIdx, iIdx, 1)}
                      >
                        Move Down
                      </button>
                      <button
                        type="button"
                        className="btn btn-danger-outline btn-sm"
                        disabled={saving}
                        onClick={() => handleRemoveItem(sIdx, iIdx)}
                      >
                        Remove
                      </button>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        ))}
      </div>

      {paper.approval_history?.length > 0 && (
        <div className="card" style={{ marginTop: 18 }}>
          <div className="card-header">
            <h2>Approval History</h2>
          </div>
          <div className="card-body">
            <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
              {paper.approval_history.map((h) => (
                <li key={h.id} style={{ marginBottom: 4 }}>
                  <strong>{h.decision}</strong> by {h.actor_name} ({h.actor_role}) •{" "}
                  {formatDateTime(h.created_at)}
                  {h.comment ? ` — ${h.comment}` : ""}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}

export default function CreateQuestionPaperPage() {
  const { paperId } = useParams();
  const [searchParams] = useSearchParams();
  const initialBlueprintId = searchParams.get("blueprintId") || "";
  const { user } = useAuth();
  const navigate = useNavigate();

  const [creationMode, setCreationMode] = useState("previous_papers");
  const [savedBlueprints, setSavedBlueprints] = useState([]);
  const [schoolGroups, setSchoolGroups] = useState([]);
  const [selectedBlueprint, setSelectedBlueprint] = useState(null);
  const [step, setStep] = useState(1);
  const [savedPapers, setSavedPapers] = useState([]);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // Step 1: Examination Details
  const [examForm, setExamForm] = useState({
    board_name: BOARD_NAME,
    class_name: "Class 10",
    group_id: "",
    subject_id: "",
    medium: "English",
    subject: "Mathematics",
    exam_name: "Quarterly Examination",
    paper_heading: "QUARTERLY EXAMINATION",
    school_name_heading: user?.school_name || "",
    academic_year: "2025-2026",
    exam_date: "",
    duration: "3 Hours",
    max_marks: 100,
    instructions: DEFAULT_INSTRUCTIONS,
    include_shared_bank: false,
  });

  // Step 2: Master structure loaded strictly from an existing saved blueprint
  const [sections, setSections] = useState([]);
  const [activeSectionId, setActiveSectionId] = useState("");

  // Step 3: Approved Question Bank Selector
  const [bankQuestions, setBankQuestions] = useState([]);
  const [bankLoading, setBankLoading] = useState(false);
  const [bankFiltersMeta, setBankFiltersMeta] = useState({
    chapters: [],
    topics: [],
  });
  const [bankFilters, setBankFilters] = useState({
    search: "",
    class_name: "",
    subject: "",
    chapter: "",
    topic: "",
    marks: "",
    question_type: "",
    difficulty: "",
  });

  useEffect(() => {
    if (!activeSectionId && sections[0]) {
      setActiveSectionId(sections[0].localId);
    }
  }, [sections, activeSectionId]);

  useEffect(() => {
    if (user?.school_name && !examForm.school_name_heading) {
      setExamForm((prev) => ({
        ...prev,
        school_name_heading: user.school_name,
      }));
    }
  }, [user, examForm.school_name_heading]);

  function applySavedBlueprintToBank(bp) {
    setSelectedBlueprint(bp);
    if (!bp) {
      setSections([]);
      setActiveSectionId("");
      return;
    }
    setExamForm((prev) => ({
      ...prev,
      board_name: bp.board_name || prev.board_name,
      class_name: bp.class_name,
      group_id: bp.group_id ? String(bp.group_id) : "",
      subject_id: bp.subject_id ? String(bp.subject_id) : "",
      medium: bp.medium || prev.medium,
      subject: bp.subject,
      academic_year: bp.academic_year || prev.academic_year,
      exam_name: bp.exam_name || prev.exam_name,
      paper_heading: (bp.exam_name || prev.exam_name).toUpperCase(),
      duration: bp.duration || prev.duration,
      max_marks: Number(bp.max_marks) || 100,
      instructions: bp.instructions || DEFAULT_INSTRUCTIONS,
    }));
    const mapped = (bp.sections || []).map((s) => ({
      localId: makeSectionId(),
      section_name: s.section_name,
      question_type: s.question_type,
      num_questions: s.num_questions,
      marks_per_question: s.marks_per_question,
      allow_internal_or: Boolean(s.allow_internal_or),
      allow_duplicates: Boolean(s.allow_duplicates),
      items: [],
    }));
    setSections(mapped);
    setActiveSectionId(mapped[0]?.localId || "");
  }

  const loadSavedPapers = useCallback(async () => {
    try {
      const [data, bps, grps] = await Promise.all([
        fetchGeneratedPapers(),
        fetchBlueprints().catch(() => []),
        fetchSchoolGroups({ class_name: "Class 12", active_only: true }).catch(() => []),
      ]);
      setSavedPapers(data || []);
      setSavedBlueprints(bps || []);
      setSchoolGroups(grps || []);
      if (initialBlueprintId && bps?.length) {
        const bp = bps.find((b) => String(b.id) === String(initialBlueprintId));
        if (bp) {
          applySavedBlueprintToBank(bp);
        }
      }
    } catch {
      // ignore initial list failure
    }
  }, [initialBlueprintId]);

  useEffect(() => {
    if (!paperId) {
      loadSavedPapers();
    }
  }, [paperId, loadSavedPapers]);

  const loadApprovedBank = useCallback(async () => {
    setBankLoading(true);
    try {
      const [meta, items] = await Promise.all([
        fetchQuestionBankFilters(examForm.include_shared_bank),
        fetchQuestionBank({
          ...bankFilters,
          include_shared: examForm.include_shared_bank,
        }),
      ]);
      setBankFiltersMeta({
        chapters: meta.chapters || [],
        topics: meta.topics || [],
      });
      setBankQuestions(items || []);
    } catch (err) {
      setError(err.message || "Failed to load approved Question Bank.");
    } finally {
      setBankLoading(false);
    }
  }, [bankFilters, examForm.include_shared_bank]);

  useEffect(() => {
    if (step === 3 && !paperId) {
      const timer = setTimeout(loadApprovedBank, 180);
      return () => clearTimeout(timer);
    }
  }, [step, paperId, loadApprovedBank]);

  const blueprintTotal = useMemo(
    () =>
      sections.reduce(
        (sum, s) => sum + (Number(s.num_questions) || 0) * (Number(s.marks_per_question) || 0),
        0
      ),
    [sections]
  );

  const selectedTotal = useMemo(
    () =>
      sections.reduce(
        (sum, s) => sum + s.items.length * (Number(s.marks_per_question) || 0),
        0
      ),
    [sections]
  );

  const allSelectedIds = useMemo(() => {
    const ids = new Set();
    sections.forEach((s) => {
      s.items.forEach((it) => {
        ids.add(it.question.id);
        if (it.or_question) ids.add(it.or_question.id);
      });
    });
    return ids;
  }, [sections]);

  if (paperId) {
    return <GeneratedPaperPreview paperId={paperId} />;
  }

  function addSection() {
    const newSec = {
      localId: makeSectionId(),
      section_name: `PART - ${sections.length + 1}`,
      question_type: "Short Answer",
      num_questions: 1,
      marks_per_question: 2,
      allow_internal_or: false,
      allow_duplicates: false,
      items: [],
    };
    setSections((prev) => [...prev, newSec]);
    setActiveSectionId(newSec.localId);
  }

  function removeSection(localId) {
    if (sections.length <= 1) {
      setError("At least one section is required in the blueprint.");
      return;
    }
    const next = sections.filter((s) => s.localId !== localId);
    setSections(next);
    if (activeSectionId === localId && next[0]) {
      setActiveSectionId(next[0].localId);
    }
  }

  function updateSection(localId, patch) {
    setSections((prev) =>
      prev.map((s) => (s.localId === localId ? { ...s, ...patch } : s))
    );
  }

  function addQuestionToActiveSection(question) {
    setError("");
    const active = sections.find((s) => s.localId === activeSectionId);
    if (!active) return;

    if (!active.allow_duplicates && allSelectedIds.has(question.id)) {
      setError(
        `Question #${question.id} is already selected. Enable "Allow Duplicates" on this section if intentional.`
      );
      return;
    }
    if (active.items.length >= Number(active.num_questions)) {
      setError(
        `Section '${active.section_name}' already has ${active.num_questions} question(s) selected.`
      );
      return;
    }
    updateSection(active.localId, {
      items: [...active.items, { question, or_question: null }],
    });
  }

  function attachOrQuestion(sectionLocalId, itemIndex, orQuestion) {
    setError("");
    const sec = sections.find((s) => s.localId === sectionLocalId);
    if (!sec) return;
    if (!sec.allow_duplicates && allSelectedIds.has(orQuestion.id)) {
      setError(`Question #${orQuestion.id} is already used in this paper.`);
      return;
    }
    const updatedItems = sec.items.map((it, idx) =>
      idx === itemIndex ? { ...it, or_question: orQuestion } : it
    );
    updateSection(sectionLocalId, { items: updatedItems });
  }

  function removeQuestionFromSection(sectionLocalId, itemIndex) {
    const sec = sections.find((s) => s.localId === sectionLocalId);
    if (!sec) return;
    updateSection(sectionLocalId, {
      items: sec.items.filter((_, idx) => idx !== itemIndex),
    });
  }

  function moveQuestionInSection(sectionLocalId, itemIndex, direction) {
    const sec = sections.find((s) => s.localId === sectionLocalId);
    if (!sec) return;
    const target = itemIndex + direction;
    if (target < 0 || target >= sec.items.length) return;
    const next = [...sec.items];
    const [moved] = next.splice(itemIndex, 1);
    next.splice(target, 0, moved);
    updateSection(sectionLocalId, { items: next });
  }

  async function handleGeneratePaper() {
    setError("");
    setSuccess("");
    if (!examForm.exam_name.trim()) {
      setError("Examination name is required.");
      return;
    }
    if (sections.every((s) => s.items.length === 0)) {
      setError("Please select at least one HOD-approved question from the Question Bank.");
      return;
    }

    setSubmitting(true);
    try {
      const created = await createGeneratedPaper({
        board_name: examForm.board_name,
        class_name: examForm.class_name,
        group_id:
          examForm.class_name === "Class 12" && examForm.group_id
            ? Number(examForm.group_id)
            : null,
        subject_id:
          examForm.class_name === "Class 12" && examForm.subject_id
            ? Number(examForm.subject_id)
            : null,
        medium: examForm.medium,
        subject: examForm.subject,
        exam_name: examForm.exam_name.trim(),
        paper_heading: examForm.paper_heading.trim() || examForm.exam_name.trim(),
        school_name_heading:
          examForm.school_name_heading.trim() || user?.school_name || "School",
        academic_year: examForm.academic_year,
        exam_date: examForm.exam_date || null,
        duration: examForm.duration.trim(),
        max_marks: selectedBlueprint ? Number(selectedBlueprint.max_marks) : (Number(examForm.max_marks) || 0),
        instructions: examForm.instructions,
        blueprint_id: selectedBlueprint ? selectedBlueprint.id : null,
        include_shared_bank: examForm.include_shared_bank,
        sections: sections.map((s) => ({
          section_name: s.section_name.trim(),
          question_type: s.question_type,
          num_questions: Number(s.num_questions) || 1,
          marks_per_question: Number(s.marks_per_question) || 1,
          allow_internal_or: Boolean(s.allow_internal_or),
          allow_duplicates: Boolean(s.allow_duplicates),
          items: s.items.map((it) => ({
            question_id: it.question.id,
            or_question_id: it.or_question ? it.or_question.id : null,
          })),
        })),
      });
      navigate(`/teacher/create-paper/${created.id}`);
    } catch (err) {
      setError(err.message || "Failed to generate question paper.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDeleteSaved(id) {
    try {
      await deleteGeneratedPaper(id);
      setSuccess("Generated paper deleted.");
      loadSavedPapers();
    } catch (err) {
      setError(err.message || "Failed to delete generated paper.");
    }
  }

  const activeSection = sections.find((s) => s.localId === activeSectionId);
  const marksMatchMax = blueprintTotal === Number(examForm.max_marks);
  const selectedMatchMax = selectedTotal === Number(examForm.max_marks);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Create New Question Paper</h1>
          <p>
            Choose a generation method below. All generated papers go through
            Teacher manual review and <strong>HOD approval</strong> before final
            Approved download (PDF, DOCX, PNG, JPG).
          </p>
        </div>
        <Link to="/teacher/blueprints" className="btn btn-secondary">
          Manage Blueprints ({savedBlueprints.length})
        </Link>
      </div>

      {/* Generation Method Selector */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))",
          gap: 12,
          marginBottom: 20,
        }}
      >
        <button
          type="button"
          className={`btn ${creationMode === "previous_papers" ? "btn-primary" : "btn-secondary"}`}
          style={{ padding: "12px 14px", textAlign: "left" }}
          onClick={() => setCreationMode("previous_papers")}
        >
          <strong>Option 1:</strong> Previous Papers (AI)
        </button>
        <button
          type="button"
          className={`btn ${creationMode === "question_bank" ? "btn-primary" : "btn-secondary"}`}
          style={{ padding: "12px 14px", textAlign: "left" }}
          onClick={() => setCreationMode("question_bank")}
        >
          <strong>Option 2:</strong> Approved Questions
        </button>
        <button
          type="button"
          className={`btn ${creationMode === "ai_syllabus" ? "btn-primary" : "btn-secondary"}`}
          style={{ padding: "12px 14px", textAlign: "left" }}
          onClick={() => setCreationMode("ai_syllabus")}
        >
          <strong>Option 3:</strong> Syllabus &amp; Blueprint (AI)
        </button>
        <button
          type="button"
          className={`btn ${creationMode === "manual" ? "btn-primary" : "btn-secondary"}`}
          style={{ padding: "12px 14px", textAlign: "left" }}
          onClick={() => setCreationMode("manual")}
        >
          <strong>Manual:</strong> Create From Scratch
        </button>
      </div>

      {creationMode === "previous_papers" && (
        <PreviousPaperGeneratorPanel
          initialBlueprintId={initialBlueprintId}
          onCreated={(newId) => navigate(`/teacher/create-paper/${newId}`)}
        />
      )}

      {creationMode === "ai_syllabus" && (
        <AISyllabusFromBlueprintPanel
          initialBlueprintId={initialBlueprintId}
          onCreated={(newId) => navigate(`/teacher/create-paper/${newId}`)}
        />
      )}

      {creationMode === "manual" && (
        <ManualFromBlueprintPanel
          initialBlueprintId={initialBlueprintId}
          onCreated={(newId) => navigate(`/teacher/create-paper/${newId}`)}
        />
      )}

      {creationMode === "question_bank" && (
      <>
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

      <div className="builder-step-tabs" role="tablist">
        <button
          type="button"
          className={`step-tab ${step === 1 ? "active" : ""}`}
          onClick={() => setStep(1)}
        >
          1. Examination Details
        </button>
        <button
          type="button"
          className={`step-tab ${step === 2 ? "active" : ""}`}
          onClick={() => setStep(2)}
        >
          2. Select Saved Blueprint{" "}
          {selectedBlueprint ? `(${selectedBlueprint.max_marks} Marks)` : "(Required)"}
        </button>
        <button
          type="button"
          className={`step-tab ${step === 3 ? "active" : ""}`}
          onClick={() => setStep(3)}
        >
          3. Select Approved Questions ({selectedTotal} / {examForm.max_marks} Marks)
        </button>
      </div>

      {step === 1 && (
        <div className="card" style={{ marginBottom: 20 }}>
          <div className="card-header">
            <h2>Examination Details</h2>
          </div>
          <div className="card-body">
            <div className="form-grid">
              <div className="form-group">
                <label>Board Name</label>
                <select
                  className="form-control"
                  value={examForm.board_name}
                  onChange={(e) =>
                    setExamForm({ ...examForm, board_name: e.target.value })
                  }
                >
                  <option value={BOARD_NAME}>{BOARD_NAME}</option>
                </select>
              </div>
              <div className="form-group">
                <label>School Name</label>
                <input
                  type="text"
                  className="form-control"
                  value={examForm.school_name_heading}
                  onChange={(e) =>
                    setExamForm({
                      ...examForm,
                      school_name_heading: e.target.value,
                    })
                  }
                />
              </div>
              <ClassGroupSubjectFields
                className={examForm.class_name}
                groupId={examForm.group_id}
                subject={examForm.subject}
                subjectId={examForm.subject_id}
                groups={schoolGroups}
                onClassChange={(nextClass) => {
                  setExamForm((prev) => ({
                    ...prev,
                    class_name: nextClass,
                    group_id: "",
                    subject_id: "",
                    subject: nextClass === "Class 10" ? "Mathematics" : "",
                  }));
                  setSelectedBlueprint(null);
                  setSections([]);
                }}
                onGroupChange={(chosen) => {
                  setExamForm((prev) => ({
                    ...prev,
                    group_id: chosen ? String(chosen.id) : "",
                    subject_id: "",
                    subject: "",
                  }));
                  setSelectedBlueprint(null);
                  setSections([]);
                }}
                onSubjectChange={({ name, id }) => {
                  setExamForm((prev) => ({
                    ...prev,
                    subject: name,
                    subject_id: id ? String(id) : "",
                  }));
                  setSelectedBlueprint(null);
                  setSections([]);
                }}
              />
              <div className="form-group">
                <label>Medium</label>
                <select
                  className="form-control"
                  value={examForm.medium}
                  onChange={(e) =>
                    setExamForm({ ...examForm, medium: e.target.value })
                  }
                >
                  <option value="English">English</option>
                </select>
              </div>
              <div className="form-group">
                <label>Academic Year</label>
                <select
                  className="form-control"
                  value={examForm.academic_year}
                  onChange={(e) =>
                    setExamForm({ ...examForm, academic_year: e.target.value })
                  }
                >
                  {ACADEMIC_YEARS.map((y) => (
                    <option key={y} value={y}>
                      {y}
                    </option>
                  ))}
                </select>
              </div>
              <div className="form-group">
                <label>Examination Name</label>
                <input
                  type="text"
                  className="form-control"
                  value={examForm.exam_name}
                  onChange={(e) =>
                    setExamForm({ ...examForm, exam_name: e.target.value })
                  }
                  placeholder="e.g. Quarterly Examination"
                />
              </div>
              <div className="form-group">
                <label>Paper Heading</label>
                <input
                  type="text"
                  className="form-control"
                  value={examForm.paper_heading}
                  onChange={(e) =>
                    setExamForm({ ...examForm, paper_heading: e.target.value })
                  }
                />
              </div>
              <div className="form-group">
                <label>Examination Date</label>
                <input
                  type="date"
                  className="form-control"
                  value={examForm.exam_date}
                  onChange={(e) =>
                    setExamForm({ ...examForm, exam_date: e.target.value })
                  }
                />
              </div>
              <div className="form-group">
                <label>Duration</label>
                <input
                  type="text"
                  className="form-control"
                  value={examForm.duration}
                  onChange={(e) =>
                    setExamForm({ ...examForm, duration: e.target.value })
                  }
                  placeholder="e.g. 3 Hours"
                />
              </div>
              <div className="form-group">
                <label>Maximum Marks (Loaded from Saved Blueprint)</label>
                <input
                  type="number"
                  className="form-control"
                  value={selectedBlueprint ? selectedBlueprint.max_marks : examForm.max_marks}
                  disabled
                  title="Select a saved blueprint in Step 2 to change total marks"
                />
              </div>
            </div>

            <div className="form-group">
              <label>General Examination Instructions</label>
              <textarea
                className="form-control"
                rows={3}
                value={examForm.instructions}
                onChange={(e) =>
                  setExamForm({ ...examForm, instructions: e.target.value })
                }
              />
            </div>

            <div style={{ display: "flex", justifyContent: "flex-end" }}>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => setStep(2)}
              >
                Next: Select Saved Blueprint
              </button>
            </div>
          </div>
        </div>
      )}

      {step === 2 && (
        <div className="card" style={{ marginBottom: 20 }}>
          <div className="card-header">
            <h2>Select Existing Saved Blueprint</h2>
            <Link to="/teacher/blueprints" className="btn btn-secondary btn-sm">
              Open Blueprint Management
            </Link>
          </div>
          <div className="card-body">
            <p style={{ fontSize: 13, color: "#475569", marginTop: 0 }}>
              Choose a saved blueprint for <strong>{examForm.class_name}</strong> —{" "}
              <strong>{examForm.subject}</strong>. All total marks, sections, question
              types, unit/chapter weightage, difficulty balance, internal OR choices,
              duration, and instructions load automatically from your saved blueprint.
            </p>

            <SavedBlueprintPicker
              className={examForm.class_name}
              groupId={examForm.group_id}
              subject={examForm.subject}
              blueprints={savedBlueprints}
              selectedBlueprintId={selectedBlueprint?.id || ""}
              onSelectBlueprint={applySavedBlueprintToBank}
            />

            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                marginTop: 18,
              }}
            >
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setStep(1)}
              >
                Back
              </button>
              <button
                type="button"
                className="btn btn-primary"
                disabled={!selectedBlueprint}
                onClick={() => setStep(3)}
              >
                Next: Select Approved Questions
              </button>
            </div>
          </div>
        </div>
      )}

      {step === 3 && (
        <div>
          <div
            className={`alert ${selectedMatchMax ? "alert-success" : "alert-info"}`}
          >
            Selected Marks: <strong>{selectedTotal}</strong> / Maximum Marks:{" "}
            <strong>{examForm.max_marks}</strong> (OR alternatives are counted
            once.)
          </div>

          <div className="selector-split-grid" style={{ marginBottom: 20 }}>
            {/* Left: Approved Question Bank */}
            <div className="card">
              <div className="card-header">
                <h2>Approved Question Bank</h2>
                <label style={{ fontSize: 12.5, display: "flex", gap: 6 }}>
                  <input
                    type="checkbox"
                    checked={examForm.include_shared_bank}
                    onChange={(e) =>
                      setExamForm({
                        ...examForm,
                        include_shared_bank: e.target.checked,
                      })
                    }
                  />
                  Include shared schools
                </label>
              </div>
              <div className="card-body">
                <div style={{ marginBottom: 10 }}>
                  <input
                    type="text"
                    className="form-control"
                    placeholder="Search approved questions..."
                    value={bankFilters.search}
                    onChange={(e) =>
                      setBankFilters({ ...bankFilters, search: e.target.value })
                    }
                  />
                </div>
                <div className="bank-filters-grid" style={{ gridTemplateColumns: "repeat(2, minmax(0, 1fr))" }}>
                  <select
                    className="form-control"
                    value={bankFilters.class_name}
                    onChange={(e) =>
                      setBankFilters({
                        ...bankFilters,
                        class_name: e.target.value,
                      })
                    }
                  >
                    <option value="">All Classes</option>
                    {CLASSES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                  <select
                    className="form-control"
                    value={bankFilters.subject}
                    onChange={(e) =>
                      setBankFilters({ ...bankFilters, subject: e.target.value })
                    }
                  >
                    <option value="">All Subjects</option>
                    {SUBJECTS.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                  <select
                    className="form-control"
                    value={bankFilters.chapter}
                    onChange={(e) =>
                      setBankFilters({ ...bankFilters, chapter: e.target.value })
                    }
                  >
                    <option value="">All Chapters</option>
                    {bankFiltersMeta.chapters.map((ch) => (
                      <option key={ch} value={ch}>
                        {ch}
                      </option>
                    ))}
                  </select>
                  <select
                    className="form-control"
                    value={bankFilters.topic}
                    onChange={(e) =>
                      setBankFilters({ ...bankFilters, topic: e.target.value })
                    }
                  >
                    <option value="">All Topics</option>
                    {bankFiltersMeta.topics.map((tp) => (
                      <option key={tp} value={tp}>
                        {tp}
                      </option>
                    ))}
                  </select>
                  <select
                    className="form-control"
                    value={bankFilters.marks}
                    onChange={(e) =>
                      setBankFilters({ ...bankFilters, marks: e.target.value })
                    }
                  >
                    <option value="">All Marks</option>
                    {[1, 2, 3, 4, 5, 10].map((m) => (
                      <option key={m} value={String(m)}>
                        {m} Marks
                      </option>
                    ))}
                  </select>
                  <select
                    className="form-control"
                    value={bankFilters.question_type}
                    onChange={(e) =>
                      setBankFilters({
                        ...bankFilters,
                        question_type: e.target.value,
                      })
                    }
                  >
                    <option value="">All Types</option>
                    {QUESTION_TYPES.map((t) => (
                      <option key={t} value={t}>
                        {t}
                      </option>
                    ))}
                  </select>
                  <select
                    className="form-control"
                    value={bankFilters.difficulty}
                    onChange={(e) =>
                      setBankFilters({
                        ...bankFilters,
                        difficulty: e.target.value,
                      })
                    }
                  >
                    <option value="">All Difficulties</option>
                    {DIFFICULTIES.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </div>

                {bankLoading ? (
                  <div className="empty-state">
                    <div className="spinner" style={{ margin: "0 auto 8px" }} />
                    <p>Loading approved questions...</p>
                  </div>
                ) : bankQuestions.length === 0 ? (
                  <div className="empty-state">
                    <h3>No HOD-approved questions found</h3>
                    <p>
                      Only HOD-approved questions from the Question Bank can be
                      selected here.
                    </p>
                  </div>
                ) : (
                  <div style={{ display: "grid", gap: 10, maxHeight: 520, overflowY: "auto" }}>
                    {bankQuestions.map((q) => {
                      const alreadyUsed = allSelectedIds.has(q.id);
                      return (
                        <div key={q.id} className="duplicate-col">
                          <div className="question-badges" style={{ marginBottom: 6 }}>
                            <span className="q-num-badge">{q.question_number}</span>
                            <span className="q-meta-pill">{q.class_name}</span>
                            <span className="q-meta-pill">{q.subject}</span>
                            <span className="q-meta-pill">{q.marks} Marks</span>
                            <span className="q-meta-pill">{q.question_type}</span>
                            {alreadyUsed && (
                              <span className="status-badge status-approved">Selected</span>
                            )}
                          </div>
                          <div style={{ fontSize: 13.5, marginBottom: 6 }}>
                            {q.question_text}
                          </div>
                          <div className="table-actions" style={{ flexWrap: "wrap" }}>
                            <button
                              type="button"
                              className="btn btn-primary btn-sm"
                              onClick={() => addQuestionToActiveSection(q)}
                            >
                              + Add to {activeSection?.section_name || "Section"}
                            </button>
                            {activeSection?.allow_internal_or &&
                              activeSection.items.length > 0 && (
                                <button
                                  type="button"
                                  className="btn btn-secondary btn-sm"
                                  onClick={() =>
                                    attachOrQuestion(
                                      activeSection.localId,
                                      activeSection.items.length - 1,
                                      q
                                    )
                                  }
                                >
                                  Set as OR for last Q
                                </button>
                              )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>

            {/* Right: Selected Questions by Section */}
            <div className="card">
              <div className="card-header">
                <h2>Selected Questions</h2>
              </div>
              <div className="card-body">
                {sections.map((sec) => (
                  <div
                    key={sec.localId}
                    onClick={() => setActiveSectionId(sec.localId)}
                    style={{
                      border: `1.5px solid ${
                        activeSectionId === sec.localId
                          ? "var(--primary)"
                          : "var(--border-color)"
                      }`,
                      borderRadius: "var(--radius-sm)",
                      padding: 12,
                      marginBottom: 12,
                      cursor: "pointer",
                      background:
                        activeSectionId === sec.localId ? "#f0f7ff" : "#ffffff",
                    }}
                  >
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        fontWeight: 700,
                        marginBottom: 8,
                      }}
                    >
                      <span>
                        {sec.section_name} ({sec.question_type})
                      </span>
                      <span>
                        {sec.items.length}/{sec.num_questions} Qs •{" "}
                        {sec.items.length * sec.marks_per_question}/
                        {sec.num_questions * sec.marks_per_question} Marks
                      </span>
                    </div>

                    {sec.items.length === 0 ? (
                      <div style={{ fontSize: 12.5, color: "var(--text-muted)" }}>
                        Click this section and choose approved questions on the left.
                      </div>
                    ) : (
                      <div style={{ display: "grid", gap: 8 }}>
                        {sec.items.map((it, idx) => (
                          <div
                            key={`${sec.localId}-${idx}`}
                            style={{
                              background: "#ffffff",
                              border: "1px solid var(--border-color)",
                              borderRadius: 6,
                              padding: 8,
                              fontSize: 13,
                            }}
                          >
                            <div>
                              <strong>{idx + 1}. </strong>
                              {it.question.question_text}
                            </div>
                            {it.or_question && (
                              <div
                                style={{
                                  marginTop: 4,
                                  color: "#92400e",
                                  fontSize: 12.5,
                                }}
                              >
                                <strong>(OR)</strong>{" "}
                                {it.or_question.question_text}
                              </div>
                            )}
                            <div className="table-actions" style={{ marginTop: 6 }}>
                              <button
                                type="button"
                                className="btn btn-secondary btn-sm"
                                disabled={idx === 0}
                                onClick={(e) => {
                                  e.stopPropagation();
                                  moveQuestionInSection(sec.localId, idx, -1);
                                }}
                              >
                                Up
                              </button>
                              <button
                                type="button"
                                className="btn btn-secondary btn-sm"
                                disabled={idx === sec.items.length - 1}
                                onClick={(e) => {
                                  e.stopPropagation();
                                  moveQuestionInSection(sec.localId, idx, 1);
                                }}
                              >
                                Down
                              </button>
                              <button
                                type="button"
                                className="btn btn-danger-outline btn-sm"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  removeQuestionFromSection(sec.localId, idx);
                                }}
                              >
                                Remove
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}

                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => setStep(2)}
                  >
                    Back to Blueprint
                  </button>
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={submitting}
                    onClick={handleGeneratePaper}
                  >
                    {submitting
                      ? "Generating Paper..."
                      : "Generate & Preview Question Paper"}
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
      </>
      )}

      {/* Saved Generated Papers List */}
      <div className="card">
        <div className="card-header">
          <h2>Previously Generated Question Papers ({savedPapers.length})</h2>
        </div>
        {savedPapers.length === 0 ? (
          <div className="empty-state">
            <p>No question papers generated yet.</p>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Heading &amp; Method</th>
                  <th>Class &amp; Subject</th>
                  <th>Marks</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {savedPapers.map((sp) => {
                  const st = sp.paper_status || "Draft";
                  const badgeCls =
                    st === "Approved"
                      ? "status-badge status-approved"
                      : st === "Rejected"
                      ? "status-badge status-rejected"
                      : st === "Pending HOD Approval"
                      ? "status-badge status-review"
                      : st === "Returned for Correction"
                      ? "status-badge status-processing"
                      : "status-badge";
                  const locked = st === "Pending HOD Approval" || st === "Approved";
                  return (
                    <tr key={sp.id}>
                      <td>#{sp.id}</td>
                      <td>
                        <strong>{sp.paper_heading}</strong>
                        <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                          {sp.exam_name} • {sp.academic_year} • {sp.generation_mode}
                        </div>
                      </td>
                      <td>
                        {sp.class_name}
                        {sp.group_name ? ` (${sp.group_name})` : ""}
                        <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                          {sp.subject}
                        </div>
                      </td>
                      <td>
                        {sp.calculated_total_marks} / {sp.max_marks}
                        <div style={{ fontSize: 11.5, color: sp.marks_valid ? "#15803d" : "#b91c1c" }}>
                          {sp.marks_valid ? "Valid" : "Mismatch"}
                        </div>
                      </td>
                      <td>
                        <span className={badgeCls}>{st}</span>
                        {sp.hod_comment && (
                          <div style={{ fontSize: 11.5, color: "#475569", marginTop: 3 }}>
                            {sp.hod_comment}
                          </div>
                        )}
                      </td>
                      <td>{formatDateTime(sp.created_at)}</td>
                      <td>
                        <div className="table-actions">
                          <Link
                            to={`/teacher/create-paper/${sp.id}`}
                            className="btn btn-primary btn-sm"
                          >
                            {st === "Approved"
                              ? "Download Approved Paper"
                              : locked
                              ? "View Paper"
                              : "Review / Submit"}
                          </Link>
                          {!locked && (
                            <button
                              type="button"
                              className="btn btn-danger-outline btn-sm"
                              onClick={() => handleDeleteSaved(sp.id)}
                            >
                              Delete
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
