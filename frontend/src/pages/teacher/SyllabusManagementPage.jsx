import React, { useEffect, useState } from "react";
import ClassGroupSubjectFields from "../../components/ClassGroupSubjectFields";
import { formatDateTime } from "../../components/PaperDetailsModal";
import {
  deleteSyllabus,
  downloadSyllabus,
  fetchSchoolGroups,
  fetchSyllabusConfig,
  fetchSyllabusDetail,
  fetchSyllabuses,
  replaceSyllabusFile,
  updateSyllabus,
  uploadSyllabus,
} from "../../services/api";

const ALLOWED_SYLLABUS_EXTS = [".pdf", ".docx", ".jpg", ".jpeg", ".png"];
const YEARS = ["2024-2025", "2025-2026", "2026-2027"];

export default function SyllabusManagementPage() {
  const [syllabuses, setSyllabuses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Upload form
  const [title, setTitle] = useState("");
  const [className, setClassName] = useState("Class 10");
  const [groupId, setGroupId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [subject, setSubject] = useState("Mathematics");
  const [schoolGroups, setSchoolGroups] = useState([]);
  const [academicYear, setAcademicYear] = useState("2025-2026");
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadConfig, setUploadConfig] = useState({
    max_upload_size_mb: 50,
    allowed_formats: ["PDF", "DOCX", "JPG", "PNG"],
  });

  // Selected syllabus editor
  const [active, setActive] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [expandedUnits, setExpandedUnits] = useState({});
  const [showAllChapters, setShowAllChapters] = useState({});
  const [editTitle, setEditTitle] = useState("");
  const [editRawText, setEditRawText] = useState("");
  const [editUnits, setEditUnits] = useState([]);
  const [saving, setSaving] = useState(false);

  // Quick Edit Title modal state (lightweight rename without resending chapters)
  const [renamingSyl, setRenamingSyl] = useState(null);
  const [renameValue, setRenameValue] = useState("");
  const [renamingBusy, setRenamingBusy] = useState(false);

  async function loadAll() {
    setLoading(true);
    try {
      const [list, cfg, grps] = await Promise.all([
        fetchSyllabuses(),
        fetchSyllabusConfig().catch(() => null),
        fetchSchoolGroups({ class_name: "Class 12", active_only: true }).catch(() => []),
      ]);
      setSyllabuses(list);
      setSchoolGroups(grps || []);
      if (cfg && cfg.max_upload_size_mb) {
        setUploadConfig(cfg);
      }
    } catch (err) {
      setError(err.message || "Failed to load syllabuses.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  function populateEditor(syl) {
    setActive(syl);
    setEditTitle(syl.title || "");
    setEditRawText((syl.raw_text || "").slice(0, 100000));
    setEditUnits(
      (syl.units || []).map((u) => ({
        unit_number: u.unit_number,
        unit_name: u.unit_name,
        chapters: (u.chapters || []).map((c) => ({
          chapter_number: c.chapter_number || "",
          chapter_name: c.chapter_name,
          topicsText: (c.topics || []).join(", "),
        })),
      }))
    );
    setExpandedUnits({ 0: true });
    setShowAllChapters({});
  }

  async function openEditor(syl) {
    setError("");
    setSuccess("");
    if (Array.isArray(syl.units)) {
      populateEditor(syl);
      return;
    }
    setLoadingDetail(true);
    try {
      const full = await fetchSyllabusDetail(syl.id);
      populateEditor(full);
    } catch (err) {
      setError(err.message || "Failed to load syllabus details.");
    } finally {
      setLoadingDetail(false);
    }
  }

  function validateSelectedSyllabusFile(selected) {
    if (!selected) return "";
    const lowerName = selected.name.toLowerCase();
    const okExt = ALLOWED_SYLLABUS_EXTS.some((ext) => lowerName.endsWith(ext));
    if (!okExt) {
      return "Unsupported format. Allowed syllabus formats: PDF, DOCX, JPG, PNG.";
    }
    const maxBytes = (uploadConfig.max_upload_size_mb || 50) * 1024 * 1024;
    if (selected.size > maxBytes) {
      const actualMb = (selected.size / (1024 * 1024)).toFixed(2);
      return `Selected file (${actualMb} MB) exceeds the configured maximum upload size of ${uploadConfig.max_upload_size_mb} MB.`;
    }
    return "";
  }

  async function handleUpload(e) {
    e.preventDefault();
    if (!file) {
      setError("Please select a syllabus file (PDF, DOCX, JPG, or PNG).");
      return;
    }
    const clientErr = validateSelectedSyllabusFile(file);
    if (clientErr) {
      setError(clientErr);
      return;
    }
    if (className === "Class 12" && (!groupId || !subject)) {
      setError("Please select a Class 12 academic group and subject.");
      return;
    }
    if (!subject) {
      setError("Please select a subject.");
      return;
    }
    setError("");
    setSuccess("");
    setUploading(true);
    setUploadProgress(0);
    try {
      const fd = new FormData();
      fd.append("board_name", "Tamil Nadu State Board (Samacheer Kalvi)");
      fd.append("class_name", className);
      fd.append("medium", "English");
      fd.append("subject", subject);
      if (className === "Class 12" && groupId) {
        fd.append("group_id", String(groupId));
      }
      if (className === "Class 12" && subjectId) {
        fd.append("subject_id", String(subjectId));
      }
      fd.append("academic_year", academicYear);
      fd.append("title", title.trim());
      fd.append("file", file);
      const created = await uploadSyllabus(fd, (pct) => setUploadProgress(pct));
      setSyllabuses((prev) => [created, ...prev]);
      setTitle("");
      setFile(null);
      setUploadProgress(0);
      setSuccess(
        `Syllabus '${created.title}' uploaded (${created.extraction_status}, ${created.unit_count} unit(s), ${created.chapter_count} chapter(s)).`
      );
      openEditor(created);
    } catch (err) {
      setError(err.message || "Failed to upload syllabus.");
    } finally {
      setUploading(false);
    }
  }

  async function handleSaveEdits() {
    if (!active) return;
    if (!editTitle.trim()) {
      setError("Syllabus title cannot be empty.");
      return;
    }
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const payload = {
        title: editTitle.trim(),
        raw_text: editRawText,
        units: editUnits.map((u) => ({
          unit_number: String(u.unit_number || "1"),
          unit_name: String(u.unit_name || "Unit").trim(),
          chapters: (u.chapters || []).map((c) => ({
            chapter_number: String(c.chapter_number || "").trim(),
            chapter_name: String(c.chapter_name || "Chapter").trim(),
            topics: (c.topicsText || "")
              .split(",")
              .map((t) => t.trim())
              .filter(Boolean),
          })),
        })),
      };
      const updated = await updateSyllabus(active.id, payload);
      setSyllabuses((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      openEditor(updated);
      setSuccess("Syllabus structure saved successfully.");
    } catch (err) {
      setError(err.message || "Failed to save syllabus edits.");
    } finally {
      setSaving(false);
    }
  }

  function openRenameModal(syl) {
    setError("");
    setSuccess("");
    setRenamingSyl(syl);
    setRenameValue(syl.title || "");
  }

  async function handleRenameSubmit(e) {
    e.preventDefault();
    if (!renamingSyl) return;
    const cleaned = renameValue.trim();
    if (!cleaned) {
      setError("Syllabus title cannot be empty.");
      return;
    }
    setRenamingBusy(true);
    setError("");
    setSuccess("");
    try {
      const updated = await updateSyllabus(renamingSyl.id, { title: cleaned });
      setSyllabuses((prev) =>
        prev.map((s) =>
          s.id === updated.id
            ? { ...s, title: updated.title, updated_at: updated.updated_at }
            : s
        )
      );
      if (active?.id === updated.id) {
        setActive((prev) =>
          prev ? { ...prev, title: updated.title, updated_at: updated.updated_at } : prev
        );
        setEditTitle(updated.title);
      }
      setRenamingSyl(null);
      setRenameValue("");
      setSuccess(`Syllabus title updated to '${updated.title}'.`);
    } catch (err) {
      setError(err.message || "Failed to update syllabus title.");
    } finally {
      setRenamingBusy(false);
    }
  }

  async function handleReplace(sylId, newFile) {
    if (!newFile) return;
    const clientErr = validateSelectedSyllabusFile(newFile);
    if (clientErr) {
      setError(clientErr);
      return;
    }
    setError("");
    setSuccess("");
    try {
      const fd = new FormData();
      fd.append("file", newFile);
      const updated = await replaceSyllabusFile(sylId, fd);
      setSyllabuses((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      if (active?.id === sylId) openEditor(updated);
      setSuccess("Syllabus file replaced and re-extracted successfully.");
    } catch (err) {
      setError(err.message || "Failed to replace syllabus file.");
    }
  }

  async function handleDelete(syl) {
    if (!window.confirm(`Delete syllabus "${syl.title}"? This will remove the file permanently.`)) {
      return;
    }
    setError("");
    setSuccess("");
    try {
      await deleteSyllabus(syl.id);
      setSyllabuses((prev) => prev.filter((s) => s.id !== syl.id));
      if (active?.id === syl.id) setActive(null);
      setSuccess(`Deleted syllabus '${syl.title}'.`);
    } catch (err) {
      setError(err.message || "Failed to delete syllabus.");
    }
  }

  function addUnit() {
    setEditUnits((prev) => [
      ...prev,
      {
        unit_number: String(prev.length + 1),
        unit_name: "",
        chapters: [{ chapter_number: "1", chapter_name: "", topicsText: "" }],
      },
    ]);
  }

  function addChapter(uIdx) {
    setEditUnits((prev) =>
      prev.map((u, idx) =>
        idx === uIdx
          ? {
              ...u,
              chapters: [
                ...u.chapters,
                {
                  chapter_number: String(u.chapters.length + 1),
                  chapter_name: "",
                  topicsText: "",
                },
              ],
            }
          : u
      )
    );
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Syllabus Management</h1>
          <p>
            Upload subject syllabuses (PDF, DOCX, JPG, PNG), review extracted units
            and chapters, edit manually if needed, and use them for AI question paper
            generation.
          </p>
        </div>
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
      {loadingDetail && (
        <div className="alert alert-info">Loading syllabus units &amp; chapters...</div>
      )}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <h2>Upload New Syllabus</h2>
        </div>
        <div className="card-body">
          <form onSubmit={handleUpload}>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))",
                gap: 14,
              }}
            >
              <div className="form-group">
                <label>Board</label>
                <input
                  type="text"
                  className="form-control"
                  value="Tamil Nadu State Board"
                  disabled
                />
              </div>
              <ClassGroupSubjectFields
                className={className}
                groupId={groupId}
                subject={subject}
                subjectId={subjectId}
                groups={schoolGroups}
                groupsLoading={loading}
                onClassChange={(nextClass) => {
                  setClassName(nextClass);
                  setGroupId("");
                  setSubjectId("");
                  setSubject(nextClass === "Class 10" ? "Mathematics" : "");
                }}
                onGroupChange={(chosen) => {
                  setGroupId(chosen ? String(chosen.id) : "");
                  setSubjectId("");
                  setSubject("");
                }}
                onSubjectChange={({ name, id }) => {
                  setSubject(name);
                  setSubjectId(id ? String(id) : "");
                }}
              />
              <div className="form-group">
                <label>Medium</label>
                <input type="text" className="form-control" value="English" disabled />
              </div>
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
            </div>

            <div
              style={{
                display: "grid",
                gridTemplateColumns: "1fr 1fr",
                gap: 14,
                marginTop: 6,
              }}
            >
              <div className="form-group">
                <label>Syllabus Title (optional)</label>
                <input
                  type="text"
                  className="form-control"
                  placeholder="e.g. Class 10 Mathematics Full Term Syllabus"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                />
              </div>
              <div className="form-group">
                <label>
                  Syllabus File (PDF, DOCX, JPG, PNG — Max {uploadConfig.max_upload_size_mb} MB)
                </label>
                <input
                  type="file"
                  className="form-control"
                  accept=".pdf,.docx,.jpg,.jpeg,.png"
                  onChange={(e) => {
                    const picked = e.target.files?.[0] || null;
                    setFile(picked);
                    const msg = validateSelectedSyllabusFile(picked);
                    setError(msg);
                  }}
                  required
                />
                {file && (
                  <div style={{ fontSize: 12, color: "#475569", marginTop: 4 }}>
                    Selected: <strong>{file.name}</strong> (
                    {(file.size / (1024 * 1024)).toFixed(2)} MB / max{" "}
                    {uploadConfig.max_upload_size_mb} MB)
                  </div>
                )}
              </div>
            </div>

            {uploading && (
              <div style={{ marginBottom: 12 }}>
                <div style={{ fontSize: 12.5, marginBottom: 4 }}>
                  {uploadProgress < 100
                    ? `Uploading syllabus... ${uploadProgress}%`
                    : "Upload complete — extracting syllabus text & chapters..."}
                </div>
                <div
                  style={{
                    height: 8,
                    background: "#e2e8f0",
                    borderRadius: 99,
                    overflow: "hidden",
                  }}
                >
                  <div
                    style={{
                      width: `${uploadProgress}%`,
                      height: "100%",
                      background: "#2563eb",
                      transition: "width 0.2s ease",
                    }}
                  />
                </div>
              </div>
            )}

            <div style={{ display: "flex", alignItems: "center", gap: 14, flexWrap: "wrap" }}>
              <button type="submit" className="btn btn-primary" disabled={uploading}>
                {uploading ? "Uploading & Extracting..." : "Upload & Extract Syllabus"}
              </button>
              <span style={{ fontSize: 12.5, color: "#64748b" }}>
                Maximum upload size: <strong>{uploadConfig.max_upload_size_mb} MB</strong>{" "}
                (PDF, DOCX, JPG, PNG — configurable by System Administrator)
              </span>
            </div>
          </form>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <h2>Uploaded Syllabuses ({syllabuses.length})</h2>
        </div>
        <div className="card-body">
          {loading ? (
            <div>Loading syllabuses...</div>
          ) : syllabuses.length === 0 ? (
            <div className="empty-state">
              <p>No syllabuses uploaded yet.</p>
            </div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Title</th>
                    <th>Class / Subject</th>
                    <th>File</th>
                    <th>Units / Chapters</th>
                    <th>Status</th>
                    <th>Updated</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {syllabuses.map((s) => (
                    <tr key={s.id}>
                      <td>
                        <strong>{s.title}</strong>
                        <div style={{ fontSize: 12, color: "#64748b" }}>
                          {s.academic_year}
                        </div>
                      </td>
                      <td>
                        {s.class_name}
                        {s.group_name ? ` (${s.group_name})` : ""} — {s.subject}
                      </td>
                      <td>{s.file_type}</td>
                      <td>
                        {s.unit_count} / {s.chapter_count}
                      </td>
                      <td>
                        <span className="status-badge">{s.extraction_status}</span>
                      </td>
                      <td>{formatDateTime(s.updated_at)}</td>
                      <td>
                        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                          <button
                            type="button"
                            className="btn btn-primary"
                            onClick={() => openRenameModal(s)}
                          >
                            Edit Title
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() => openEditor(s)}
                          >
                            View / Edit
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() =>
                              downloadSyllabus(s.id, s.original_filename).catch((e) =>
                                setError(e.message)
                              )
                            }
                          >
                            Download
                          </button>
                          <label className="btn btn-secondary" style={{ cursor: "pointer" }}>
                            Replace
                            <input
                              type="file"
                              style={{ display: "none" }}
                              accept=".pdf,.docx,.jpg,.jpeg,.png"
                              onChange={(e) => {
                                const f = e.target.files?.[0];
                                if (f) handleReplace(s.id, f);
                                e.target.value = "";
                              }}
                            />
                          </label>
                          <button
                            type="button"
                            className="btn btn-danger"
                            onClick={() => handleDelete(s)}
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

      {renamingSyl && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-panel" style={{ maxWidth: 480 }}>
            <div className="modal-header">
              <h3>Edit Syllabus Title</h3>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={renamingBusy}
                onClick={() => setRenamingSyl(null)}
              >
                Close
              </button>
            </div>
            <form onSubmit={handleRenameSubmit}>
              <div className="modal-body">
                <div className="form-group" style={{ marginBottom: 0 }}>
                  <label htmlFor="rename-syllabus-title">Syllabus Title</label>
                  <input
                    id="rename-syllabus-title"
                    type="text"
                    className="form-control"
                    required
                    maxLength={200}
                    autoFocus
                    value={renameValue}
                    onChange={(e) => setRenameValue(e.target.value)}
                    disabled={renamingBusy}
                  />
                </div>
              </div>
              <div className="modal-footer">
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={renamingBusy}
                  onClick={() => setRenamingSyl(null)}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={renamingBusy}
                >
                  {renamingBusy ? "Saving..." : "Save Title"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {active && (
        <div className="card">
          <div
            className="card-header"
            style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
          >
            <h2>Edit Extracted Syllabus: {active.title}</h2>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setActive(null)}
            >
              Close
            </button>
          </div>
          <div className="card-body">
            {active.extraction_error && (
              <div className="alert alert-error">{active.extraction_error}</div>
            )}
            <div className="form-group">
              <label>Syllabus Title</label>
              <input
                type="text"
                className="form-control"
                value={editTitle}
                onChange={(e) => setEditTitle(e.target.value)}
              />
            </div>

            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                margin: "14px 0 8px",
              }}
            >
              <h3 style={{ margin: 0 }}>Units, Chapters &amp; Topics</h3>
              <button type="button" className="btn btn-secondary" onClick={addUnit}>
                + Add Unit
              </button>
            </div>

            {editUnits.map((u, uIdx) => {
              const isExpanded = Boolean(expandedUnits[uIdx]);
              const isShowingAll = Boolean(showAllChapters[uIdx]);
              const visibleChapters = isShowingAll
                ? u.chapters
                : u.chapters.slice(0, 25);
              return (
              <div
                key={uIdx}
                style={{
                  border: "1px solid #cbd5e1",
                  borderRadius: 8,
                  padding: 12,
                  marginBottom: 12,
                  background: "#f8fafc",
                }}
              >
                <div style={{ display: "grid", gridTemplateColumns: "90px 100px 1fr auto", gap: 8 }}>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() =>
                      setExpandedUnits((prev) => ({ ...prev, [uIdx]: !prev[uIdx] }))
                    }
                  >
                    {isExpanded ? "Hide" : `Show (${u.chapters.length})`}
                  </button>
                  <input
                    className="form-control"
                    placeholder="Unit #"
                    value={u.unit_number}
                    onChange={(e) =>
                      setEditUnits((prev) =>
                        prev.map((x, i) =>
                          i === uIdx ? { ...x, unit_number: e.target.value } : x
                        )
                      )
                    }
                  />
                  <input
                    className="form-control"
                    placeholder="Unit name"
                    value={u.unit_name}
                    onChange={(e) =>
                      setEditUnits((prev) =>
                        prev.map((x, i) =>
                          i === uIdx ? { ...x, unit_name: e.target.value } : x
                        )
                      )
                    }
                  />
                  <button
                    type="button"
                    className="btn btn-danger"
                    onClick={() =>
                      setEditUnits((prev) => prev.filter((_, i) => i !== uIdx))
                    }
                  >
                    Remove Unit
                  </button>
                </div>

                {isExpanded && (
                <div style={{ marginTop: 10, paddingLeft: 16 }}>
                  {visibleChapters.map((c, cIdx) => (
                    <div
                      key={cIdx}
                      style={{
                        display: "grid",
                        gridTemplateColumns: "80px 1fr 1.2fr auto",
                        gap: 8,
                        marginBottom: 8,
                      }}
                    >
                      <input
                        className="form-control"
                        placeholder="Ch #"
                        value={c.chapter_number}
                        onChange={(e) =>
                          setEditUnits((prev) =>
                            prev.map((unit, ui) =>
                              ui !== uIdx
                                ? unit
                                : {
                                    ...unit,
                                    chapters: unit.chapters.map((ch, ci) =>
                                      ci === cIdx
                                        ? { ...ch, chapter_number: e.target.value }
                                        : ch
                                    ),
                                  }
                            )
                          )
                        }
                      />
                      <input
                        className="form-control"
                        placeholder="Chapter name"
                        value={c.chapter_name}
                        onChange={(e) =>
                          setEditUnits((prev) =>
                            prev.map((unit, ui) =>
                              ui !== uIdx
                                ? unit
                                : {
                                    ...unit,
                                    chapters: unit.chapters.map((ch, ci) =>
                                      ci === cIdx
                                        ? { ...ch, chapter_name: e.target.value }
                                        : ch
                                    ),
                                  }
                            )
                          )
                        }
                      />
                      <input
                        className="form-control"
                        placeholder="Topics (comma-separated)"
                        value={c.topicsText}
                        onChange={(e) =>
                          setEditUnits((prev) =>
                            prev.map((unit, ui) =>
                              ui !== uIdx
                                ? unit
                                : {
                                    ...unit,
                                    chapters: unit.chapters.map((ch, ci) =>
                                      ci === cIdx
                                        ? { ...ch, topicsText: e.target.value }
                                        : ch
                                    ),
                                  }
                            )
                          )
                        }
                      />
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() =>
                          setEditUnits((prev) =>
                            prev.map((unit, ui) =>
                              ui !== uIdx
                                ? unit
                                : {
                                    ...unit,
                                    chapters: unit.chapters.filter((_, ci) => ci !== cIdx),
                                  }
                            )
                          )
                        }
                      >
                        ×
                      </button>
                    </div>
                  ))}
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => addChapter(uIdx)}
                    >
                      + Add Chapter
                    </button>
                    {u.chapters.length > 25 && (
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() =>
                          setShowAllChapters((prev) => ({
                            ...prev,
                            [uIdx]: !prev[uIdx],
                          }))
                        }
                      >
                        {isShowingAll
                          ? "Show first 25"
                          : `Show all ${u.chapters.length} chapters`}
                      </button>
                    )}
                  </div>
                </div>
                )}
              </div>
              );
            })}

            <div className="form-group">
              <label>Extracted Raw Text (Editable Reference)</label>
              <textarea
                className="form-control"
                rows={6}
                value={editRawText}
                onChange={(e) => setEditRawText(e.target.value)}
              />
            </div>

            <button
              type="button"
              className="btn btn-primary"
              onClick={handleSaveEdits}
              disabled={saving}
            >
              {saving ? "Saving..." : "Save Syllabus Changes"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
