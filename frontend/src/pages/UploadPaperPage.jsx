import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import ClassGroupSubjectFields from "../components/ClassGroupSubjectFields";
import { formatFileSize } from "../components/PaperDetailsModal";
import { useAuth } from "../context/AuthContext";
import {
  detectPaperMetadata,
  fetchSchoolGroups,
  fetchSchools,
  fetchUploadMetadata,
  uploadQuestionPaper,
} from "../services/api";

const MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024;
const ALLOWED_EXTENSIONS = [".pdf", ".jpg", ".jpeg", ".png"];

export default function UploadPaperPage() {
  const { user } = useAuth();
  const fileInputRef = useRef(null);

  const [metadata, setMetadata] = useState({
    board_name: "Tamil Nadu State Board (Samacheer Kalvi)",
    classes: ["Class 10", "Class 12"],
    mediums: ["English"],
    subjects: ["Mathematics", "Science", "Social Science", "English"],
    academic_years: ["2024-2025", "2025-2026", "2026-2027"],
    examination_types: [
      "Quarterly",
      "Half Yearly",
      "Revision Test",
      "Model Exam",
      "Annual / Public Exam",
    ],
  });
  const [schools, setSchools] = useState([]);
  const [groups, setGroups] = useState([]);

  const [formState, setFormState] = useState({
    board_name: "Tamil Nadu State Board (Samacheer Kalvi)",
    class_name: "Class 10",
    group_id: "",
    subject_id: "",
    medium: "English",
    subject: "Mathematics",
    academic_year: "2025-2026",
    examination_type: "Quarterly",
    school_id: "",
  });

  const [selectedFile, setSelectedFile] = useState(null);
  const [detecting, setDetecting] = useState(false);
  const [detectionResult, setDetectionResult] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [errorMessage, setErrorMessage] = useState("");
  const [successPaper, setSuccessPaper] = useState(null);

  useEffect(() => {
    let active = true;
    async function loadOptions() {
      try {
        const [metaRes, schoolList, groupList] = await Promise.all([
          fetchUploadMetadata(),
          fetchSchools(),
          fetchSchoolGroups({ class_name: "Class 12", active_only: true }).catch(() => []),
        ]);
        if (!active) return;

        setMetadata(metaRes);
        setSchools(schoolList);
        setGroups(groupList || []);
        setFormState((prev) => ({
          ...prev,
          board_name: metaRes.board_name,
          class_name: metaRes.classes[0] || "",
          medium: metaRes.mediums[0] || "",
          subject: metaRes.subjects[0] || "",
          academic_year:
            metaRes.academic_years[1] || metaRes.academic_years[0] || "",
          examination_type: metaRes.examination_types[0] || "",
          school_id:
            user?.school_id != null
              ? String(user.school_id)
              : schoolList[0]
              ? String(schoolList[0].id)
              : "",
        }));
      } catch (err) {
        if (active) {
          setErrorMessage(err.message || "Failed to load upload options.");
        }
      }
    }
    loadOptions();
    return () => {
      active = false;
    };
  }, [user]);

  function validateClientFile(file) {
    if (!file) return "Please select a question paper file.";

    const nameLower = file.name.toLowerCase();
    const hasAllowedExt = ALLOWED_EXTENSIONS.some((ext) =>
      nameLower.endsWith(ext)
    );
    if (!hasAllowedExt) {
      return "Unsupported file format. Only PDF, JPG, and PNG files are accepted.";
    }
    if (file.size === 0) {
      return "The selected file is empty.";
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      return "File size exceeds the maximum allowed limit of 20 MB.";
    }
    return "";
  }

  async function handleFileSelected(file) {
    setErrorMessage("");
    setSuccessPaper(null);
    setDetectionResult(null);
    if (!file) return;

    const validationError = validateClientFile(file);
    if (validationError) {
      setSelectedFile(null);
      setErrorMessage(validationError);
      return;
    }

    setSelectedFile(file);
    setDetecting(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const detected = await detectPaperMetadata(fd);
      setDetectionResult(detected);
      if (detected) {
        setFormState((prev) => ({
          ...prev,
          board_name: detected.board_name || prev.board_name,
          class_name: detected.class_name || prev.class_name,
          group_id:
            detected.class_name === "Class 12" && detected.group_id
              ? String(detected.group_id)
              : "",
          subject_id:
            detected.class_name === "Class 12" && detected.subject_id
              ? String(detected.subject_id)
              : "",
          subject: detected.subject || prev.subject,
          medium: detected.medium || prev.medium,
          academic_year: detected.academic_year || prev.academic_year,
          examination_type: detected.examination_type || prev.examination_type,
        }));
      }
    } catch {
      setDetectionResult({
        uncertain: true,
        note: "Automatic detection could not read this file. Please confirm Class, Group, and Subject manually before saving.",
      });
    } finally {
      setDetecting(false);
    }
  }

  function handleRemoveFile() {
    setSelectedFile(null);
    setDetectionResult(null);
    setUploadProgress(0);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }

  function handleDrop(event) {
    event.preventDefault();
    setIsDragging(false);
    if (uploading) return;
    const droppedFile = event.dataTransfer.files?.[0];
    if (droppedFile) {
      handleFileSelected(droppedFile);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setErrorMessage("");
    setSuccessPaper(null);

    if (!formState.school_id) {
      setErrorMessage("Please select a participating school.");
      return;
    }

    const clientFileError = validateClientFile(selectedFile);
    if (clientFileError) {
      setErrorMessage(clientFileError);
      return;
    }

    const payload = new FormData();
    payload.append("board_name", formState.board_name);
    payload.append("class_name", formState.class_name);
    if (formState.class_name === "Class 12" && formState.group_id) {
      payload.append("group_id", formState.group_id);
    }
    if (formState.class_name === "Class 12" && formState.subject_id) {
      payload.append("subject_id", formState.subject_id);
    }
    payload.append("medium", formState.medium);
    payload.append("subject", formState.subject);
    payload.append("academic_year", formState.academic_year);
    payload.append("examination_type", formState.examination_type);
    payload.append("school_id", formState.school_id);
    payload.append("file", selectedFile);

    setUploading(true);
    setUploadProgress(0);

    try {
      const created = await uploadQuestionPaper(payload, (percent) => {
        setUploadProgress(percent);
      });
      setSuccessPaper(created);
      handleRemoveFile();
    } catch (err) {
      setErrorMessage(err.message || "Question paper upload failed.");
    } finally {
      setUploading(false);
    }
  }

  const schoolLocked = user?.role !== "Platform Admin";

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Upload Question Paper</h1>
          <p>
            Submit Tamil Nadu State Board question papers for secure storage and
            upcoming digitisation.
          </p>
        </div>
        <Link to="/teacher/my-papers" className="btn btn-secondary">
          View My Uploaded Papers
        </Link>
      </div>

      {errorMessage && (
        <div className="alert alert-error" role="alert">
          {errorMessage}
        </div>
      )}

      {successPaper && (
        <div className="alert alert-success" role="status">
          <strong>Upload successful:</strong> &ldquo;
          {successPaper.original_filename}&rdquo; has been saved with status{" "}
          <strong>{successPaper.status}</strong> (Paper ID #{successPaper.id}).
          Automatic OCR extraction has started (<code>Uploaded</code> →{" "}
          <code>Processing</code> → <code>In review</code>).{" "}
          <Link
            to={`/teacher/extractions/${successPaper.id}`}
            style={{ textDecoration: "underline", fontWeight: 600 }}
          >
            View Extraction Results
          </Link>{" "}
          |{" "}
          <Link to="/teacher/my-papers" style={{ textDecoration: "underline" }}>
            Open My Uploaded Papers
          </Link>
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <h2>Question Paper Metadata &amp; File</h2>
        </div>

        <form className="card-body" onSubmit={handleSubmit}>
          <div className="form-grid">
            <div className="form-group">
              <label htmlFor="board_name">Board Name</label>
              <select
                id="board_name"
                className="form-control"
                value={formState.board_name}
                onChange={(e) =>
                  setFormState({ ...formState, board_name: e.target.value })
                }
                disabled={uploading}
              >
                <option value={metadata.board_name}>
                  {metadata.board_name}
                </option>
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="school_id">School Name</label>
              <select
                id="school_id"
                className="form-control"
                value={formState.school_id}
                onChange={(e) =>
                  setFormState({ ...formState, school_id: e.target.value })
                }
                disabled={uploading || schoolLocked}
              >
                {schools.length === 0 && (
                  <option value="">No schools configured</option>
                )}
                {schools.map((school) => (
                  <option key={school.id} value={String(school.id)}>
                    {school.school_name}
                  </option>
                ))}
              </select>
            </div>

            <ClassGroupSubjectFields
              className={formState.class_name}
              groupId={formState.group_id}
              subject={formState.subject}
              subjectId={formState.subject_id}
              groups={groups}
              disabled={uploading}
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
              <label htmlFor="medium">Medium</label>
              <select
                id="medium"
                className="form-control"
                value={formState.medium}
                onChange={(e) =>
                  setFormState({ ...formState, medium: e.target.value })
                }
                disabled={uploading}
              >
                {metadata.mediums.map((med) => (
                  <option key={med} value={med}>
                    {med}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="academic_year">Academic Year</label>
              <select
                id="academic_year"
                className="form-control"
                value={formState.academic_year}
                onChange={(e) =>
                  setFormState({ ...formState, academic_year: e.target.value })
                }
                disabled={uploading}
              >
                {metadata.academic_years.map((year) => (
                  <option key={year} value={year}>
                    {year}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="examination_type">Examination Type</label>
              <select
                id="examination_type"
                className="form-control"
                value={formState.examination_type}
                onChange={(e) =>
                  setFormState({
                    ...formState,
                    examination_type: e.target.value,
                  })
                }
                disabled={uploading}
              >
                {metadata.examination_types.map((exam) => (
                  <option key={exam} value={exam}>
                    {exam}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="form-group">
            <label>Question Paper File (PDF, JPG, PNG • Max 20 MB)</label>
            <div
              className={`dropzone ${isDragging ? "dragging" : ""}`}
              onDragOver={(e) => {
                e.preventDefault();
                if (!uploading) setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              onClick={() => !uploading && fileInputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if ((e.key === "Enter" || e.key === " ") && !uploading) {
                  fileInputRef.current?.click();
                }
              }}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                style={{ display: "none" }}
                onChange={(e) => handleFileSelected(e.target.files?.[0])}
                disabled={uploading}
              />
              <div className="dropzone-title">
                Drag and drop your question paper file here
              </div>
              <div className="dropzone-hint">
                Supported formats: PDF, JPG, PNG up to 20 MB. Content signature
                is verified on upload.
              </div>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={(e) => {
                  e.stopPropagation();
                  fileInputRef.current?.click();
                }}
                disabled={uploading}
              >
                Browse Files
              </button>
            </div>

            {selectedFile && (
              <div className="selected-file-box">
                <div>
                  <div className="selected-file-name">{selectedFile.name}</div>
                  <div className="selected-file-size">
                    Size: {formatFileSize(selectedFile.size)}
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-danger-outline btn-sm"
                  onClick={handleRemoveFile}
                  disabled={uploading}
                >
                  Remove File
                </button>
              </div>
            )}

            {detecting && (
              <div className="alert alert-info" style={{ marginTop: 10 }}>
                Automatically identifying Class, Subject, Group, Board, Medium,
                and Academic Year using OCR &amp; AI...
              </div>
            )}

            {detectionResult && !detecting && (
              <div
                className={`alert ${
                  detectionResult.uncertain ? "alert-info" : "alert-success"
                }`}
                style={{ marginTop: 10 }}
              >
                <strong>
                  {detectionResult.uncertain
                    ? "Please Confirm Detected Details:"
                    : "Detected Question Paper Details (Please Review):"}
                </strong>{" "}
                {detectionResult.class_name || "Class unknown"}
                {detectionResult.group_name
                  ? ` (${detectionResult.group_name})`
                  : ""}{" "}
                • {detectionResult.subject || "Subject unknown"} •{" "}
                {detectionResult.academic_year || "Year unknown"} •{" "}
                {detectionResult.examination_type || "Exam unknown"}
                {detectionResult.confidence
                  ? ` [Confidence: ${detectionResult.confidence}]`
                  : ""}
                {detectionResult.note && (
                  <div style={{ fontSize: 12.5, marginTop: 4 }}>
                    {detectionResult.note}
                  </div>
                )}
                <div style={{ fontSize: 12, marginTop: 4 }}>
                  You can correct any field above before clicking Upload.
                </div>
              </div>
            )}

            {uploading && (
              <div style={{ marginTop: 12 }}>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    fontSize: 12.5,
                    fontWeight: 600,
                  }}
                >
                  <span>Uploading and validating file...</span>
                  <span>{uploadProgress}%</span>
                </div>
                <div className="progress-track">
                  <div
                    className="progress-fill"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              </div>
            )}
          </div>

          <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={uploading || !selectedFile}
            >
              {uploading ? "Uploading..." : "Upload Question Paper"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
