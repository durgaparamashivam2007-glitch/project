import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { formatDateTime } from "../../components/PaperDetailsModal";
import StatusBadge from "../../components/StatusBadge";
import { useAuth } from "../../context/AuthContext";
import {
  fetchPaperExtraction,
  fetchPapers,
  triggerPaperExtraction,
} from "../../services/api";

function ExtractionPaperList() {
  const { user } = useAuth();
  const [papers, setPapers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busyPaperId, setBusyPaperId] = useState(null);

  const loadList = useCallback(async () => {
    setError("");
    try {
      const data = await fetchPapers(
        user?.role === "Teacher" ? { mine_only: true } : {}
      );
      setPapers(data.items || []);
    } catch (err) {
      setError(err.message || "Failed to load papers for extraction.");
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    loadList();
  }, [loadList]);

  useEffect(() => {
    const hasProcessing = papers.some((p) => p.status === "Processing");
    if (!hasProcessing) return;
    const timer = setInterval(loadList, 2500);
    return () => clearInterval(timer);
  }, [papers, loadList]);

  async function handleRunExtraction(paperId) {
    setError("");
    setBusyPaperId(paperId);
    try {
      await triggerPaperExtraction(paperId);
      await loadList();
    } catch (err) {
      setError(err.message || "Failed to trigger extraction.");
    } finally {
      setBusyPaperId(null);
    }
  }

  const basePath =
    user?.role === "Teacher"
      ? "/teacher/extractions"
      : user?.role === "HOD"
      ? "/hod/extractions"
      : "/platform-admin/extractions";

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>OCR Extraction Results</h1>
          <p>
            Automatically detect digital vs scanned PDFs, run PyMuPDF /
            PaddleOCR extraction, and inspect parsed question paper items.
          </p>
        </div>
        {user?.role === "Teacher" && (
          <Link to="/teacher/upload" className="btn btn-primary">
            Upload Question Paper
          </Link>
        )}
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <h2>Uploaded Papers &amp; Extraction Status</h2>
        </div>

        {loading ? (
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 10px" }} />
            <p>Loading extraction status...</p>
          </div>
        ) : papers.length === 0 ? (
          <div className="empty-state">
            <h3>No question papers available for extraction</h3>
            <p>Upload a PDF, JPG, or PNG question paper to extract questions automatically.</p>
            {user?.role === "Teacher" && (
              <Link to="/teacher/upload" className="btn btn-primary">
                Upload First Paper
              </Link>
            )}
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Paper</th>
                  <th>Class &amp; Subject</th>
                  <th>Paper Status</th>
                  <th>Detected Type</th>
                  <th>OCR Engine</th>
                  <th>Extracted Qs</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {papers.map((paper) => (
                  <tr key={paper.id}>
                    <td>
                      <strong>{paper.original_filename}</strong>
                      <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                        #{paper.id} • {paper.file_type} •{" "}
                        {formatDateTime(paper.uploaded_at)}
                      </div>
                      {paper.extraction_status === "Failed" && paper.extraction_error && (
                        <div style={{ fontSize: 12, color: "var(--danger)", marginTop: 4 }}>
                          {paper.extraction_error}
                        </div>
                      )}
                    </td>
                    <td>
                      {paper.class_name}
                      <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                        {paper.subject}
                      </div>
                    </td>
                    <td>
                      <StatusBadge status={paper.status} />
                      <div style={{ fontSize: 11.5, color: "var(--text-muted)", marginTop: 4 }}>
                        OCR: {paper.extraction_status || "Pending"}
                      </div>
                    </td>
                    <td>
                      {paper.pdf_type ? (
                        <span className="q-meta-pill" style={{ textTransform: "capitalize" }}>
                          {paper.pdf_type}
                          {paper.page_count ? ` (${paper.page_count}p)` : ""}
                        </span>
                      ) : (
                        <span style={{ color: "var(--text-muted)" }}>-</span>
                      )}
                    </td>
                    <td style={{ fontSize: 12.5 }}>{paper.ocr_engine || "-"}</td>
                    <td>
                      <strong>{paper.extracted_question_count || 0}</strong>
                    </td>
                    <td>
                      <div className="table-actions">
                        <Link
                          to={`${basePath}/${paper.id}`}
                          className="btn btn-primary btn-sm"
                        >
                          View Results
                        </Link>
                        {(user?.role === "Teacher" || user?.role === "Platform Admin") && (
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            disabled={
                              busyPaperId === paper.id || paper.status === "Processing"
                            }
                            onClick={() => handleRunExtraction(paper.id)}
                          >
                            {busyPaperId === paper.id
                              ? "Extracting..."
                              : paper.extraction_status === "Completed"
                              ? "Re-extract"
                              : "Run OCR"}
                          </button>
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
    </div>
  );
}

function ExtractionPaperDetail({ paperId }) {
  const { user } = useAuth();
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retrying, setRetrying] = useState(false);
  const [showRawText, setShowRawText] = useState(false);

  const loadDetail = useCallback(async () => {
    setError("");
    try {
      const data = await fetchPaperExtraction(paperId);
      setResult(data);
    } catch (err) {
      setError(err.message || "Failed to load extraction results.");
    } finally {
      setLoading(false);
    }
  }, [paperId]);

  useEffect(() => {
    setLoading(true);
    loadDetail();
  }, [loadDetail]);

  // Poll automatically while backend background task is processing
  useEffect(() => {
    if (!result || result.paper.status !== "Processing") return;
    const timer = setInterval(loadDetail, 2500);
    return () => clearInterval(timer);
  }, [result, loadDetail]);

  async function handleRetry() {
    setError("");
    setRetrying(true);
    try {
      const data = await triggerPaperExtraction(paperId);
      setResult(data);
    } catch (err) {
      setError(err.message || "OCR extraction failed.");
    } finally {
      setRetrying(false);
    }
  }

  const backPath =
    user?.role === "Teacher"
      ? "/teacher/extractions"
      : user?.role === "HOD"
      ? "/hod"
      : "/platform-admin/papers";

  const canRunOcr = user?.role === "Teacher" || user?.role === "Platform Admin";

  if (loading) {
    return (
      <div className="empty-state">
        <div className="spinner" style={{ margin: "0 auto 10px" }} />
        <p>Loading extraction results...</p>
      </div>
    );
  }

  if (error && !result) {
    return (
      <div>
        <div className="alert alert-error">{error}</div>
        <Link to={backPath} className="btn btn-secondary">
          Back
        </Link>
      </div>
    );
  }

  const paper = result?.paper;
  const questions = result?.questions || [];

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Extraction Results</h1>
          <p>
            <strong>{paper?.original_filename}</strong> — {paper?.class_name} •{" "}
            {paper?.subject} • {paper?.examination_type} ({paper?.academic_year})
          </p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <Link to={backPath} className="btn btn-secondary">
            Back to List
          </Link>
          {canRunOcr && (
            <button
              type="button"
              className="btn btn-primary"
              disabled={retrying || paper?.status === "Processing"}
              onClick={handleRetry}
            >
              {retrying
                ? "Running OCR..."
                : paper?.extraction_status === "Completed"
                ? "Re-run Extraction"
                : "Extract Questions Now"}
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      {paper?.status === "Processing" && (
        <div className="alert alert-info" role="status">
          <strong>Processing:</strong> Analyzing document type and extracting
          questions with PyMuPDF / PaddleOCR. This page refreshes automatically...
        </div>
      )}

      {paper?.extraction_status === "Failed" && paper?.extraction_error && (
        <div className="alert alert-error" role="alert">
          <strong>Extraction Issue:</strong> {paper.extraction_error}
        </div>
      )}

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <h2>Document &amp; OCR Summary</h2>
          <StatusBadge status={paper?.status || "Uploaded"} />
        </div>
        <div className="card-body">
          <div className="extraction-meta-grid">
            <div>
              <div className="detail-item-label">Document Type</div>
              <div
                className="detail-item-value"
                style={{ textTransform: "capitalize" }}
              >
                {paper?.pdf_type || "Pending detection"}
              </div>
            </div>
            <div>
              <div className="detail-item-label">Pages</div>
              <div className="detail-item-value">{paper?.page_count ?? "-"}</div>
            </div>
            <div>
              <div className="detail-item-label">OCR Engine Used</div>
              <div className="detail-item-value">{paper?.ocr_engine || "-"}</div>
            </div>
            <div>
              <div className="detail-item-label">Math Expression Extractor</div>
              <div className="detail-item-value" style={{ fontSize: 13 }}>
                {paper?.math_engine || "-"}
              </div>
            </div>
            <div>
              <div className="detail-item-label">Extracted Questions</div>
              <div className="detail-item-value">{result?.total_questions ?? 0}</div>
            </div>
            <div>
              <div className="detail-item-label">MCQ Questions</div>
              <div className="detail-item-value">{result?.mcq_count ?? 0}</div>
            </div>
            <div>
              <div className="detail-item-label">OR Alternatives</div>
              <div className="detail-item-value">{result?.or_count ?? 0}</div>
            </div>
            <div>
              <div className="detail-item-label">Questions with Math</div>
              <div className="detail-item-value">
                {result?.math_question_count ?? 0}
              </div>
            </div>
          </div>

          <div
            className="alert alert-info"
            style={{ marginTop: 16, marginBottom: 0 }}
          >
            All newly extracted questions are saved with status{" "}
            <strong>Pending Review</strong>. They are <strong>not</strong> added
            to the Approved Question Bank until reviewed and approved by the HOD.
          </div>
        </div>
      </div>

      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          marginBottom: 14,
          flexWrap: "wrap",
          gap: 10,
        }}
      >
        <h2 style={{ margin: 0, fontSize: 18 }}>
          Extracted Questions ({questions.length})
        </h2>
        <div style={{ display: "flex", gap: 10 }}>
          {result?.raw_extracted_text && (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setShowRawText((prev) => !prev)}
            >
              {showRawText ? "Hide Raw OCR Text" : "Show Raw OCR Text"}
            </button>
          )}
          {user?.role === "Teacher" && questions.length > 0 && (
            <Link to="/teacher/review-questions" className="btn btn-primary btn-sm">
              Edit &amp; Review Questions
            </Link>
          )}
        </div>
      </div>

      {showRawText && result?.raw_extracted_text && (
        <div className="card" style={{ marginBottom: 20 }}>
          <div className="card-header">
            <h2>Raw Extracted Text</h2>
          </div>
          <div className="card-body">
            <pre className="raw-text-box">{result.raw_extracted_text}</pre>
          </div>
        </div>
      )}

      {questions.length === 0 ? (
        <div className="card">
          <div className="empty-state">
            <h3>
              {paper?.status === "Processing"
                ? "Extraction in progress..."
                : "No extracted questions stored yet"}
            </h3>
            <p>
              {paper?.extraction_status === "Failed"
                ? "Inspect the extraction error above or toggle Raw OCR Text to verify the uploaded document."
                : "Click 'Extract Questions Now' to run OCR and parse question numbers, options, subquestions, marks, and OR alternatives."}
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
                  <span className="q-meta-pill">Order #{q.order_index}</span>
                  {q.page_number && (
                    <span className="q-meta-pill">Page {q.page_number}</span>
                  )}
                  {q.section_name && (
                    <span className="q-meta-pill">{q.section_name}</span>
                  )}
                  <span className="q-meta-pill">{q.marks} Marks</span>
                  <span className="q-meta-pill">{q.question_type}</span>
                </div>
                <span
                  className={`status-badge ${
                    q.status === "Approved"
                      ? "status-approved"
                      : q.status === "Rejected"
                      ? "status-rejected"
                      : "status-review"
                  }`}
                >
                  {q.status}
                </span>
              </div>

              <p className="question-body-text">{q.question_text}</p>

              {q.options?.length > 0 && (
                <div className="mcq-options-grid">
                  {q.options.map((opt, idx) => (
                    <div key={`${q.id}-opt-${idx}`} className="mcq-option-item">
                      <strong>{opt.label}</strong> {opt.text}
                    </div>
                  ))}
                </div>
              )}

              {q.subquestions?.length > 0 && (
                <div className="subquestions-list">
                  {q.subquestions.map((sub, idx) => (
                    <div key={`${q.id}-sub-${idx}`}>
                      <strong>{sub.label}</strong> {sub.text}
                    </div>
                  ))}
                </div>
              )}

              {q.has_or_alternative && q.or_alternative_text && (
                <div className="or-alternative-box">
                  <span className="or-divider-label">OR</span>
                  <div style={{ fontSize: 14, whiteSpace: "pre-wrap" }}>
                    {q.or_alternative_text}
                  </div>
                </div>
              )}

              {q.math_expressions?.length > 0 && (
                <div className="math-expr-box">
                  <div className="math-expr-title">
                    Detected Mathematical Expressions
                  </div>
                  <div className="math-expr-chips">
                    {q.math_expressions.map((expr, idx) => (
                      <code key={`${q.id}-math-${idx}`} className="math-chip">
                        {expr}
                      </code>
                    ))}
                  </div>
                </div>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

export default function ExtractionResultsPage() {
  const { paperId } = useParams();
  if (paperId) {
    return <ExtractionPaperDetail paperId={paperId} />;
  }
  return <ExtractionPaperList />;
}
