import React, { useCallback, useEffect, useState } from "react";
import { formatDateTime } from "../../components/PaperDetailsModal";
import { classifyDuplicatePair, fetchDuplicates } from "../../services/api";

const CLASSIFICATIONS = ["Same", "Variant", "Different"];

export default function DuplicateDetectionPage() {
  const [pairs, setPairs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [approvedOnly, setApprovedOnly] = useState(false);
  const [notesMap, setNotesMap] = useState({});
  const [busyKey, setBusyKey] = useState("");

  const loadDuplicates = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await fetchDuplicates(approvedOnly);
      setPairs(data || []);
    } catch (err) {
      setError(err.message || "Failed to detect duplicate questions.");
    } finally {
      setLoading(false);
    }
  }, [approvedOnly]);

  useEffect(() => {
    loadDuplicates();
  }, [loadDuplicates]);

  async function handleClassify(pair, classification) {
    const key = `${pair.question_a.id}-${pair.question_b.id}`;
    setError("");
    setSuccess("");
    setBusyKey(key);
    try {
      const updated = await classifyDuplicatePair({
        question_a_id: pair.question_a.id,
        question_b_id: pair.question_b.id,
        classification,
        notes: (notesMap[key] || "").trim() || undefined,
      });
      setPairs((prev) =>
        prev.map((item) =>
          item.question_a.id === updated.question_a.id &&
          item.question_b.id === updated.question_b.id
            ? updated
            : item
        )
      );
      setSuccess(
        `Classified ${pair.question_a.question_number} vs ${pair.question_b.question_number} as "${classification}". Both original source papers remain preserved.`
      );
    } catch (err) {
      setError(err.message || "Failed to save duplicate classification.");
    } finally {
      setBusyKey("");
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Duplicate Question Detection</h1>
          <p>
            Review exact matches and similar questions across your school's
            papers. Classify each pair as <strong>Same</strong>,{" "}
            <strong>Variant</strong>, or <strong>Different</strong>. Questions
            are never deleted or merged automatically.
          </p>
        </div>
        <label
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            fontSize: 13.5,
            fontWeight: 500,
          }}
        >
          <input
            type="checkbox"
            checked={approvedOnly}
            onChange={(e) => setApprovedOnly(e.target.checked)}
          />
          Compare approved questions only
        </label>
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

      {loading ? (
        <div className="card">
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 10px" }} />
            <p>Analyzing questions for exact and similar matches...</p>
          </div>
        </div>
      ) : pairs.length === 0 ? (
        <div className="card">
          <div className="empty-state">
            <h3>No duplicate or similar question pairs found</h3>
            <p>
              As more questions are extracted and reviewed, exact matches and
              similar questions will be flagged here for manual classification.
            </p>
          </div>
        </div>
      ) : (
        <div className="question-cards-list">
          {pairs.map((pair) => {
            const key = `${pair.question_a.id}-${pair.question_b.id}`;
            return (
              <div key={key} className="question-card">
                <div className="question-card-header">
                  <div className="question-badges">
                    <span
                      className={`status-badge ${
                        pair.match_type === "Exact"
                          ? "status-rejected"
                          : "status-review"
                      }`}
                    >
                      {pair.match_type} Match ({pair.similarity_score}%)
                    </span>
                    {pair.classification ? (
                      <span className="status-badge status-approved">
                        Classified: {pair.classification}
                      </span>
                    ) : (
                      <span className="q-meta-pill">Unclassified</span>
                    )}
                  </div>
                  {pair.classified_by_name && (
                    <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                      By {pair.classified_by_name} •{" "}
                      {formatDateTime(pair.classified_at)}
                    </span>
                  )}
                </div>

                <div className="duplicate-compare-grid">
                  <div className="duplicate-col">
                    <div className="question-badges" style={{ marginBottom: 6 }}>
                      <span className="q-num-badge">
                        {pair.question_a.question_number}
                      </span>
                      <span className="q-meta-pill">
                        ID #{pair.question_a.id}
                      </span>
                      <span className="q-meta-pill">
                        {pair.question_a.marks} Marks
                      </span>
                      <span className="q-meta-pill">
                        {pair.question_a.status}
                      </span>
                    </div>
                    <div style={{ fontSize: 14 }}>
                      {pair.question_a.question_text}
                    </div>
                    <div className="duplicate-source-meta">
                      Source: <strong>{pair.question_a.paper_name}</strong>{" "}
                      (Paper #{pair.question_a.paper_id}
                      {pair.question_a.page_number
                        ? `, Page ${pair.question_a.page_number}`
                        : ""}
                      ) • {pair.question_a.academic_year}
                    </div>
                  </div>

                  <div className="duplicate-col">
                    <div className="question-badges" style={{ marginBottom: 6 }}>
                      <span className="q-num-badge">
                        {pair.question_b.question_number}
                      </span>
                      <span className="q-meta-pill">
                        ID #{pair.question_b.id}
                      </span>
                      <span className="q-meta-pill">
                        {pair.question_b.marks} Marks
                      </span>
                      <span className="q-meta-pill">
                        {pair.question_b.status}
                      </span>
                    </div>
                    <div style={{ fontSize: 14 }}>
                      {pair.question_b.question_text}
                    </div>
                    <div className="duplicate-source-meta">
                      Source: <strong>{pair.question_b.paper_name}</strong>{" "}
                      (Paper #{pair.question_b.paper_id}
                      {pair.question_b.page_number
                        ? `, Page ${pair.question_b.page_number}`
                        : ""}
                      ) • {pair.question_b.academic_year}
                    </div>
                  </div>
                </div>

                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                    flexWrap: "wrap",
                  }}
                >
                  <input
                    type="text"
                    className="form-control"
                    style={{ flex: 1, minWidth: 220 }}
                    placeholder="Optional classification note..."
                    value={notesMap[key] ?? pair.notes ?? ""}
                    onChange={(e) =>
                      setNotesMap({ ...notesMap, [key]: e.target.value })
                    }
                    disabled={busyKey === key}
                  />
                  {CLASSIFICATIONS.map((label) => (
                    <button
                      key={label}
                      type="button"
                      className={`btn btn-secondary btn-sm ${
                        pair.classification === label ? "btn-classify-active" : ""
                      }`}
                      disabled={busyKey === key}
                      onClick={() => handleClassify(pair, label)}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
