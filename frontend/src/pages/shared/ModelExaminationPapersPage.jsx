import React, { useCallback, useEffect, useState } from "react";
import ClassGroupSubjectFields from "../../components/ClassGroupSubjectFields";
import { formatDateTime, formatFileSize } from "../../components/PaperDetailsModal";
import { useAuth } from "../../context/AuthContext";
import {
  deleteModelPaper,
  detectModelPaperMetadata,
  downloadModelPaper,
  fetchModelPaperPreviewBlobUrl,
  fetchModelPapers,
  fetchSchoolGroups,
  replaceModelPaperFile,
  toggleArchiveModelPaper,
  updateModelPaper,
  uploadModelPaper,
} from "../../services/api";

const ACADEMIC_YEARS = ["2024-2025", "2025-2026", "2026-2027"];
const EXAM_TYPES = [
  "Model Exam",
  "Quarterly",
  "Half Yearly",
  "Revision Test",
  "Annual / Public Exam",
];

function emptyForm() {
  return {
    title: "",
    class_name: "Class 10",
    group_id: "",
    subject_id: "",
    subject: "Mathematics",
    medium: "English",
    academic_year: "2025-2026",
    examination_type: "Model Exam",
    max_marks: 100,
    duration: "3 Hours",
    notes: "",
  };
}

export default function ModelExaminationPapersPage() {
  const { user } = useAuth();
  const isHod = user?.role === "HOD";

  const [papers, setPapers] = useState([]);
  const [groups, setGroups] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Filters
  const [search, setSearch] = useState("");
  const [classFilter, setClassFilter] = useState("");
  const [groupFilter, setGroupFilter] = useState("");
  const [subjectFilter, setSubjectFilter] = useState("");
  const [yearFilter, setYearFilter] = useState("");
  const [examFilter, setExamFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState(isHod ? "Active" : "Active");

  // Upload / Edit modals
  const [showUpload, setShowUpload] = useState(false);
  const [formState, setFormState] = useState(emptyForm());
  const [selectedFile, setSelectedFile] = useState(null);
  const [detecting, setDetecting] = useState(false);
  const [detectionNote, setDetectionNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [editingPaper, setEditingPaper] = useState(null);
  const [replacingPaper, setReplacingPaper] = useState(null);
  const [replaceFile, setReplaceFile] = useState(null);

  // Preview modal
  const [previewPaper, setPreviewPaper] = useState(null);
  const [previewPage, setPreviewPage] = useState(1);
  const [previewUrl, setPreviewUrl] = useState("");
  const [previewLoading, setPreviewLoading] = useState(false);

  const loadGroups = useCallback(() => {
    fetchSchoolGroups({ class_name: "Class 12", active_only: true })
      .then((res) => setGroups(res || []))
      .catch(() => setGroups([]));
  }, []);

  const loadPapers = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await fetchModelPapers({
        search: search.trim(),
        class_name: classFilter,
        group_id: groupFilter,
        subject: subjectFilter.trim(),
        academic_year: yearFilter,
        examination_type: examFilter,
        status: isHod ? statusFilter : "Active",
      });
      setPapers(data || []);
    } catch (err) {
      setError(err.message || "Failed to load model examination papers.");
    } finally {
      setLoading(false);
    }
  }, [search, classFilter, groupFilter, subjectFilter, yearFilter, examFilter, statusFilter, isHod]);

  useEffect(() => {
    loadGroups();
  }, [loadGroups]);

  useEffect(() => {
    const timer = setTimeout(loadPapers, 180);
    return () => clearTimeout(timer);
  }, [loadPapers]);

  // Load preview image blob URL when previewPaper/page changes
  useEffect(() => {
    let active = true;
    let objectUrl = "";
    if (!previewPaper) {
      setPreviewUrl("");
      return undefined;
    }
    setPreviewLoading(true);
    fetchModelPaperPreviewBlobUrl(previewPaper.id, previewPage)
      .then((url) => {
        if (!active) {
          window.URL.revokeObjectURL(url);
          return;
        }
        objectUrl = url;
        setPreviewUrl(url);
      })
      .catch((err) => {
        if (active) setError(err.message || "Failed to render preview.");
      })
      .finally(() => {
        if (active) setPreviewLoading(false);
      });
    return () => {
      active = false;
      if (objectUrl) window.URL.revokeObjectURL(objectUrl);
    };
  }, [previewPaper, previewPage]);

  async function handleFileSelectForUpload(file) {
    setSelectedFile(file || null);
    setDetectionNote("");
    if (!file) return;
    setFormState((prev) => ({
      ...prev,
      title: prev.title || file.name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " "),
    }));
    setDetecting(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const det = await detectModelPaperMetadata(fd);
      if (det) {
        setFormState((prev) => ({
          ...prev,
          class_name: det.class_name || prev.class_name,
          group_id:
            det.class_name === "Class 12" && det.group_id
              ? String(det.group_id)
              : "",
          subject_id:
            det.class_name === "Class 12" && det.subject_id
              ? String(det.subject_id)
              : "",
          subject: det.subject || prev.subject,
          academic_year: det.academic_year || prev.academic_year,
          examination_type: det.examination_type || prev.examination_type,
        }));
        setDetectionNote(
          det.uncertain
            ? "Auto-detection was uncertain. Please confirm Class, Group, Subject, Marks, and Duration manually."
            : `Detected: ${det.class_name || "-"}${det.group_name ? ` (${det.group_name})` : ""} • ${det.subject || "-"} • ${det.academic_year || "-"}`
        );
      }
    } catch {
      setDetectionNote("Could not auto-detect details. Please enter metadata manually.");
    } finally {
      setDetecting(false);
    }
  }

  async function handleUploadSubmit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    if (!selectedFile) {
      setError("Please choose a PDF, JPG, or PNG model examination paper file.");
      return;
    }
    if (!formState.title.trim()) {
      setError("Paper title is required.");
      return;
    }
    setSaving(true);
    try {
      const fd = new FormData();
      fd.append("title", formState.title.trim());
      fd.append("class_name", formState.class_name);
      if (formState.class_name === "Class 12" && formState.group_id) {
        fd.append("group_id", formState.group_id);
      }
      if (formState.class_name === "Class 12" && formState.subject_id) {
        fd.append("subject_id", formState.subject_id);
      }
      fd.append("subject", formState.subject);
      fd.append("medium", formState.medium);
      fd.append("academic_year", formState.academic_year);
      fd.append("examination_type", formState.examination_type);
      fd.append("max_marks", String(Number(formState.max_marks) || 100));
      fd.append("duration", formState.duration.trim() || "3 Hours");
      fd.append("notes", formState.notes.trim());
      fd.append("file", selectedFile);

      const created = await uploadModelPaper(fd);
      setSuccess(`Model examination paper "${created.title}" uploaded successfully.`);
      setShowUpload(false);
      setFormState(emptyForm());
      setSelectedFile(null);
      setDetectionNote("");
      loadPapers();
    } catch (err) {
      setError(err.message || "Failed to upload model paper.");
    } finally {
      setSaving(false);
    }
  }

  async function handleEditSave(e) {
    e.preventDefault();
    if (!editingPaper) return;
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      await updateModelPaper(editingPaper.id, {
        title: formState.title.trim(),
        class_name: formState.class_name,
        group_id:
          formState.class_name === "Class 12" && formState.group_id
            ? Number(formState.group_id)
            : null,
        subject_id:
          formState.class_name === "Class 12" && formState.subject_id
            ? Number(formState.subject_id)
            : null,
        subject: formState.subject,
        academic_year: formState.academic_year,
        examination_type: formState.examination_type,
        max_marks: Number(formState.max_marks) || 100,
        duration: formState.duration.trim() || "3 Hours",
        notes: formState.notes.trim(),
      });
      setSuccess(`Updated metadata for "${formState.title.trim()}".`);
      setEditingPaper(null);
      loadPapers();
    } catch (err) {
      setError(err.message || "Failed to update model paper.");
    } finally {
      setSaving(false);
    }
  }

  async function handleReplaceSubmit(e) {
    e.preventDefault();
    if (!replacingPaper || !replaceFile) return;
    setSaving(true);
    setError("");
    try {
      const fd = new FormData();
      fd.append("file", replaceFile);
      await replaceModelPaperFile(replacingPaper.id, fd);
      setSuccess(`Replaced document for "${replacingPaper.title}".`);
      setReplacingPaper(null);
      setReplaceFile(null);
      loadPapers();
    } catch (err) {
      setError(err.message || "Failed to replace file.");
    } finally {
      setSaving(false);
    }
  }

  async function handleToggleArchive(p) {
    const next = p.status === "Active" ? "Archived" : "Active";
    if (!window.confirm(`Change status of "${p.title}" to ${next}?`)) return;
    try {
      await toggleArchiveModelPaper(p.id);
      setSuccess(`Model paper "${p.title}" marked as ${next}.`);
      loadPapers();
    } catch (err) {
      setError(err.message || "Failed to change paper status.");
    }
  }

  async function handleDelete(p) {
    if (
      !window.confirm(
        `Permanently delete model examination paper "${p.title}"? (Use Archive instead if you want to keep historical records.)`
      )
    ) {
      return;
    }
    try {
      await deleteModelPaper(p.id);
      setSuccess(`Deleted model paper "${p.title}".`);
      loadPapers();
    } catch (err) {
      setError(err.message || "Failed to delete model paper.");
    }
  }

  function openEdit(p) {
    setFormState({
      title: p.title,
      class_name: p.class_name,
      group_id: p.group_id ? String(p.group_id) : "",
      subject_id: p.subject_id ? String(p.subject_id) : "",
      subject: p.subject,
      medium: p.medium || "English",
      academic_year: p.academic_year,
      examination_type: p.examination_type,
      max_marks: p.max_marks,
      duration: p.duration,
      notes: p.notes || "",
    });
    setEditingPaper(p);
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Model Examination Papers ({papers.length})</h1>
          <p>
            {isHod
              ? "Upload, organize, preview, edit, archive, and share official model examination papers for your school."
              : "View, preview, and download active model examination papers published by your school HOD."}
          </p>
        </div>
        {isHod && (
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => {
              setFormState(emptyForm());
              setSelectedFile(null);
              setDetectionNote("");
              setShowUpload(true);
            }}
          >
            + Upload Model Paper
          </button>
        )}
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

      {/* Filters */}
      <div className="card" style={{ marginBottom: 18 }}>
        <div className="card-body">
          <div style={{ marginBottom: 10 }}>
            <input
              type="text"
              className="form-control"
              placeholder="Search model papers by title or filename..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div className="bank-filters-grid">
            <select
              className="form-control"
              value={classFilter}
              onChange={(e) => {
                setClassFilter(e.target.value);
                if (e.target.value !== "Class 12") setGroupFilter("");
              }}
            >
              <option value="">All Classes</option>
              <option value="Class 10">Class 10</option>
              <option value="Class 12">Class 12</option>
            </select>

            <select
              className="form-control"
              value={groupFilter}
              disabled={classFilter === "Class 10"}
              onChange={(e) => setGroupFilter(e.target.value)}
            >
              <option value="">All Groups</option>
              {groups.map((g) => (
                <option key={g.id} value={String(g.id)}>
                  {g.group_name}
                </option>
              ))}
            </select>

            <input
              type="text"
              className="form-control"
              placeholder="Subject filter..."
              value={subjectFilter}
              onChange={(e) => setSubjectFilter(e.target.value)}
            />

            <select
              className="form-control"
              value={yearFilter}
              onChange={(e) => setYearFilter(e.target.value)}
            >
              <option value="">All Years</option>
              {ACADEMIC_YEARS.map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </select>

            <select
              className="form-control"
              value={examFilter}
              onChange={(e) => setExamFilter(e.target.value)}
            >
              <option value="">All Exam Types</option>
              {EXAM_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>

            {isHod && (
              <select
                className="form-control"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="Active">Active</option>
                <option value="Archived">Archived</option>
                <option value="All">All Statuses</option>
              </select>
            )}
          </div>
        </div>
      </div>

      {/* Papers Table */}
      <div className="card">
        {loading ? (
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 8px" }} />
            <p>Loading model examination papers...</p>
          </div>
        ) : papers.length === 0 ? (
          <div className="empty-state">
            <h3>No model examination papers found</h3>
            <p>
              {isHod
                ? "Click '+ Upload Model Paper' to add a PDF or image model examination paper."
                : "No active model examination papers match your current filters."}
            </p>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Paper Name</th>
                  <th>Class / Group</th>
                  <th>Subject</th>
                  <th>Year &amp; Exam</th>
                  <th>Marks / Duration</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {papers.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <strong>{p.title}</strong>
                      <div style={{ fontSize: 12, color: "#64748b" }}>
                        {p.original_filename} • {p.file_type} •{" "}
                        {formatFileSize(p.file_size)}
                      </div>
                    </td>
                    <td>
                      {p.class_name}
                      {p.group_name && (
                        <div style={{ fontSize: 12, color: "#475569" }}>
                          {p.group_name}
                        </div>
                      )}
                    </td>
                    <td>{p.subject}</td>
                    <td>
                      {p.academic_year}
                      <div style={{ fontSize: 12, color: "#475569" }}>
                        {p.examination_type}
                      </div>
                    </td>
                    <td>
                      <strong>{p.max_marks} Marks</strong>
                      <div style={{ fontSize: 12, color: "#475569" }}>
                        {p.duration}
                      </div>
                    </td>
                    <td>
                      <span
                        className={`status-badge ${
                          p.status === "Active"
                            ? "status-approved"
                            : "status-processing"
                        }`}
                      >
                        {p.status}
                      </span>
                      <div style={{ fontSize: 11, color: "#64748b", marginTop: 2 }}>
                        {formatDateTime(p.updated_at)}
                      </div>
                    </td>
                    <td>
                      <div className="table-actions" style={{ flexWrap: "wrap" }}>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => {
                            setPreviewPage(1);
                            setPreviewPaper(p);
                          }}
                        >
                          Preview
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => downloadModelPaper(p.id, p.original_filename)}
                        >
                          Download
                        </button>
                        {isHod && (
                          <>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => openEdit(p)}
                            >
                              Edit
                            </button>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => {
                                setReplaceFile(null);
                                setReplacingPaper(p);
                              }}
                            >
                              Replace File
                            </button>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => handleToggleArchive(p)}
                            >
                              {p.status === "Active" ? "Archive" : "Restore"}
                            </button>
                            <button
                              type="button"
                              className="btn btn-danger-outline btn-sm"
                              onClick={() => handleDelete(p)}
                            >
                              Delete
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Upload Modal */}
      {showUpload && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-panel" style={{ maxWidth: 680 }}>
            <div className="modal-header">
              <h3>Upload Model Examination Paper</h3>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setShowUpload(false)}
              >
                Close
              </button>
            </div>
            <form onSubmit={handleUploadSubmit}>
              <div className="modal-body" style={{ display: "grid", gap: 12 }}>
                <div className="form-group">
                  <label>Document File (PDF, JPG, PNG)</label>
                  <input
                    type="file"
                    className="form-control"
                    accept=".pdf,.jpg,.jpeg,.png"
                    required
                    onChange={(e) => handleFileSelectForUpload(e.target.files?.[0])}
                  />
                  {detecting && (
                    <div style={{ fontSize: 12, color: "#2563eb", marginTop: 4 }}>
                      Detecting paper details...
                    </div>
                  )}
                  {detectionNote && (
                    <div style={{ fontSize: 12, color: "#334155", marginTop: 4 }}>
                      {detectionNote}
                    </div>
                  )}
                </div>

                <div className="form-group">
                  <label>Paper Title *</label>
                  <input
                    type="text"
                    className="form-control"
                    required
                    value={formState.title}
                    onChange={(e) =>
                      setFormState({ ...formState, title: e.target.value })
                    }
                    placeholder="e.g. Class 10 Mathematics Model Paper 2026"
                  />
                </div>

                <div className="form-grid">
                  <ClassGroupSubjectFields
                    className={formState.class_name}
                    groupId={formState.group_id}
                    subject={formState.subject}
                    subjectId={formState.subject_id}
                    groups={groups}
                    onClassChange={(nextClass) =>
                      setFormState((prev) => ({
                        ...prev,
                        class_name: nextClass,
                        group_id: "",
                        subject_id: "",
                        subject: nextClass === "Class 10" ? "Mathematics" : "",
                      }))
                    }
                    onGroupChange={(chosen) =>
                      setFormState((prev) => ({
                        ...prev,
                        group_id: chosen ? String(chosen.id) : "",
                        subject_id: "",
                        subject: "",
                      }))
                    }
                    onSubjectChange={({ name, id }) =>
                      setFormState((prev) => ({
                        ...prev,
                        subject: name,
                        subject_id: id ? String(id) : "",
                      }))
                    }
                  />
                  <div className="form-group">
                    <label>Academic Year</label>
                    <select
                      className="form-control"
                      value={formState.academic_year}
                      onChange={(e) =>
                        setFormState({ ...formState, academic_year: e.target.value })
                      }
                    >
                      {ACADEMIC_YEARS.map((y) => (
                        <option key={y}>{y}</option>
                      ))}
                    </select>
                  </div>
                  <div className="form-group">
                    <label>Exam Type</label>
                    <select
                      className="form-control"
                      value={formState.examination_type}
                      onChange={(e) =>
                        setFormState({
                          ...formState,
                          examination_type: e.target.value,
                        })
                      }
                    >
                      {EXAM_TYPES.map((t) => (
                        <option key={t}>{t}</option>
                      ))}
                    </select>
                  </div>
                  <div className="form-group">
                    <label>Maximum Marks</label>
                    <input
                      type="number"
                      min={1}
                      className="form-control"
                      required
                      value={formState.max_marks}
                      onChange={(e) =>
                        setFormState({ ...formState, max_marks: e.target.value })
                      }
                    />
                  </div>
                  <div className="form-group">
                    <label>Duration</label>
                    <input
                      type="text"
                      className="form-control"
                      required
                      value={formState.duration}
                      onChange={(e) =>
                        setFormState({ ...formState, duration: e.target.value })
                      }
                    />
                  </div>
                </div>
                <div className="form-group">
                  <label>Notes (optional)</label>
                  <textarea
                    className="form-control"
                    rows={2}
                    value={formState.notes}
                    onChange={(e) =>
                      setFormState({ ...formState, notes: e.target.value })
                    }
                  />
                </div>
              </div>
              <div className="modal-footer">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setShowUpload(false)}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={saving}>
                  {saving ? "Uploading..." : "Save Model Paper"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit Metadata Modal */}
      {editingPaper && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-panel" style={{ maxWidth: 640 }}>
            <div className="modal-header">
              <h3>Edit Model Paper Metadata</h3>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setEditingPaper(null)}
              >
                Close
              </button>
            </div>
            <form onSubmit={handleEditSave}>
              <div className="modal-body" style={{ display: "grid", gap: 12 }}>
                <div className="form-group">
                  <label>Title</label>
                  <input
                    className="form-control"
                    required
                    value={formState.title}
                    onChange={(e) =>
                      setFormState({ ...formState, title: e.target.value })
                    }
                  />
                </div>
                <div className="form-grid">
                  <ClassGroupSubjectFields
                    className={formState.class_name}
                    groupId={formState.group_id}
                    subject={formState.subject}
                    subjectId={formState.subject_id}
                    groups={groups}
                    onClassChange={(nextClass) =>
                      setFormState((prev) => ({
                        ...prev,
                        class_name: nextClass,
                        group_id: "",
                        subject_id: "",
                        subject: nextClass === "Class 10" ? "Mathematics" : "",
                      }))
                    }
                    onGroupChange={(chosen) =>
                      setFormState((prev) => ({
                        ...prev,
                        group_id: chosen ? String(chosen.id) : "",
                        subject_id: "",
                        subject: "",
                      }))
                    }
                    onSubjectChange={({ name, id }) =>
                      setFormState((prev) => ({
                        ...prev,
                        subject: name,
                        subject_id: id ? String(id) : "",
                      }))
                    }
                  />
                  <div className="form-group">
                    <label>Academic Year</label>
                    <select
                      className="form-control"
                      value={formState.academic_year}
                      onChange={(e) =>
                        setFormState({ ...formState, academic_year: e.target.value })
                      }
                    >
                      {ACADEMIC_YEARS.map((y) => (
                        <option key={y}>{y}</option>
                      ))}
                    </select>
                  </div>
                  <div className="form-group">
                    <label>Exam Type</label>
                    <select
                      className="form-control"
                      value={formState.examination_type}
                      onChange={(e) =>
                        setFormState({
                          ...formState,
                          examination_type: e.target.value,
                        })
                      }
                    >
                      {EXAM_TYPES.map((t) => (
                        <option key={t}>{t}</option>
                      ))}
                    </select>
                  </div>
                  <div className="form-group">
                    <label>Maximum Marks</label>
                    <input
                      type="number"
                      min={1}
                      className="form-control"
                      value={formState.max_marks}
                      onChange={(e) =>
                        setFormState({ ...formState, max_marks: e.target.value })
                      }
                    />
                  </div>
                  <div className="form-group">
                    <label>Duration</label>
                    <input
                      className="form-control"
                      value={formState.duration}
                      onChange={(e) =>
                        setFormState({ ...formState, duration: e.target.value })
                      }
                    />
                  </div>
                </div>
                <div className="form-group">
                  <label>Notes</label>
                  <textarea
                    className="form-control"
                    rows={2}
                    value={formState.notes}
                    onChange={(e) =>
                      setFormState({ ...formState, notes: e.target.value })
                    }
                  />
                </div>
              </div>
              <div className="modal-footer">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setEditingPaper(null)}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={saving}>
                  {saving ? "Saving..." : "Save Changes"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Replace Document Modal */}
      {replacingPaper && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-panel">
            <div className="modal-header">
              <h3>Replace File: {replacingPaper.title}</h3>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setReplacingPaper(null)}
              >
                Close
              </button>
            </div>
            <form onSubmit={handleReplaceSubmit}>
              <div className="modal-body">
                <p style={{ fontSize: 13, color: "#475569", marginTop: 0 }}>
                  Current file: <strong>{replacingPaper.original_filename}</strong>
                </p>
                <input
                  type="file"
                  className="form-control"
                  accept=".pdf,.jpg,.jpeg,.png"
                  required
                  onChange={(e) => setReplaceFile(e.target.files?.[0] || null)}
                />
              </div>
              <div className="modal-footer">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setReplacingPaper(null)}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={saving}>
                  {saving ? "Replacing..." : "Replace Document"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Preview Modal */}
      {previewPaper && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-panel" style={{ maxWidth: 860 }}>
            <div className="modal-header">
              <h3>
                {previewPaper.title} ({previewPaper.class_name} •{" "}
                {previewPaper.subject} • {previewPaper.max_marks}M)
              </h3>
              <div style={{ display: "flex", gap: 8 }}>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() =>
                    downloadModelPaper(
                      previewPaper.id,
                      previewPaper.original_filename
                    )
                  }
                >
                  Download
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => setPreviewPaper(null)}
                >
                  Close
                </button>
              </div>
            </div>
            <div className="modal-body" style={{ textAlign: "center" }}>
              {previewPaper.page_count > 1 && (
                <div
                  style={{
                    display: "flex",
                    justifyContent: "center",
                    gap: 10,
                    alignItems: "center",
                    marginBottom: 10,
                  }}
                >
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    disabled={previewPage <= 1}
                    onClick={() => setPreviewPage((p) => p - 1)}
                  >
                    Prev Page
                  </button>
                  <span>
                    Page {previewPage} / {previewPaper.page_count}
                  </span>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    disabled={previewPage >= previewPaper.page_count}
                    onClick={() => setPreviewPage((p) => p + 1)}
                  >
                    Next Page
                  </button>
                </div>
              )}
              {previewLoading ? (
                <div className="empty-state">
                  <div className="spinner" style={{ margin: "0 auto 8px" }} />
                  <p>Rendering preview...</p>
                </div>
              ) : (
                previewUrl && (
                  <img
                    src={previewUrl}
                    alt={previewPaper.title}
                    style={{
                      maxWidth: "100%",
                      maxHeight: "65vh",
                      border: "1px solid #cbd5e1",
                      borderRadius: 6,
                    }}
                  />
                )
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
