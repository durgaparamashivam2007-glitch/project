import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { formatDateTime } from "../../components/PaperDetailsModal";
import { CustomPaperPreviewEditor } from "./CustomPaperModes";
import PreviousPaperGeneratorPanel from "./PreviousPaperGeneratorPanel";
import {
  AISyllabusFromBlueprintPanel,
  ManualFromBlueprintPanel,
} from "./SavedBlueprintSelector";
import {
  deleteGeneratedPaper,
  downloadGeneratedPaperExport,
  downloadGeneratedPaperImages,
  fetchBlueprints,
  fetchGeneratedPaperDetail,
  fetchGeneratedPapers,
  submitPaperToHod,
  updateGeneratedPaper,
} from "../../services/api";

const DEFAULT_INSTRUCTIONS =
  "1. Read all questions carefully before answering.\n" +
  "2. Write neatly and show all necessary steps for problem questions.\n" +
  "3. Internal OR choices carry marks once; attempt only one option where OR is given.";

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
  const navigate = useNavigate();

  const [creationMode, setCreationMode] = useState("previous_papers");
  const [savedBlueprints, setSavedBlueprints] = useState([]);
  const [savedPapers, setSavedPapers] = useState([]);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadSavedPapers = useCallback(async () => {
    try {
      const [data, bps] = await Promise.all([
        fetchGeneratedPapers(),
        fetchBlueprints().catch(() => []),
      ]);
      setSavedPapers(data || []);
      setSavedBlueprints(bps || []);
    } catch {
      // ignore initial list failure
    }
  }, []);

  useEffect(() => {
    if (!paperId) {
      loadSavedPapers();
    }
  }, [paperId, loadSavedPapers]);

  if (paperId) {
    return <GeneratedPaperPreview paperId={paperId} />;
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

      {/* Generation Method Selector */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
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
          className={`btn ${creationMode === "ai_syllabus" ? "btn-primary" : "btn-secondary"}`}
          style={{ padding: "12px 14px", textAlign: "left" }}
          onClick={() => setCreationMode("ai_syllabus")}
        >
          <strong>Option 2:</strong> Syllabus &amp; Blueprint (AI)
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
