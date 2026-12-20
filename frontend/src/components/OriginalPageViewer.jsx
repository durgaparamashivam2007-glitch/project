import React, { useEffect, useState } from "react";
import { fetchPaperPageImageBlobUrl } from "../services/api";

export default function OriginalPageViewer({
  paperId,
  paperName,
  pageNumber = 1,
  totalPages = 1,
  onPageChange,
}) {
  const [imgUrl, setImgUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!paperId || !pageNumber) {
      setImgUrl("");
      return;
    }

    let cancelled = false;
    let createdUrl = "";

    async function loadPage() {
      setLoading(true);
      setError("");
      try {
        createdUrl = await fetchPaperPageImageBlobUrl(paperId, pageNumber);
        if (!cancelled) {
          setImgUrl(createdUrl);
        } else {
          window.URL.revokeObjectURL(createdUrl);
        }
      } catch (err) {
        if (!cancelled) {
          setImgUrl("");
          setError(err.message || "Unable to load original page preview.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadPage();
    return () => {
      cancelled = true;
      if (createdUrl) {
        window.URL.revokeObjectURL(createdUrl);
      }
    };
  }, [paperId, pageNumber]);

  const maxPages = Math.max(1, totalPages || 1);

  return (
    <div className="card page-viewer-card">
      <div className="card-header">
        <div style={{ minWidth: 0 }}>
          <h2 style={{ fontSize: 15, marginBottom: 2 }}>Original Paper Page</h2>
          <div
            style={{
              fontSize: 12,
              color: "var(--text-secondary)",
              overflow: "hidden",
              textOverflow: "ellipsis",
              whiteSpace: "nowrap",
              maxWidth: 260,
            }}
            title={paperName}
          >
            {paperName || (paperId ? `Paper #${paperId}` : "No paper selected")}
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={!onPageChange || pageNumber <= 1}
            onClick={() => onPageChange && onPageChange(pageNumber - 1)}
          >
            Prev
          </button>
          <span style={{ fontSize: 12.5, fontWeight: 600, minWidth: 72, textAlign: "center" }}>
            Page {pageNumber} / {maxPages}
          </span>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={!onPageChange || pageNumber >= maxPages}
            onClick={() => onPageChange && onPageChange(pageNumber + 1)}
          >
            Next
          </button>
        </div>
      </div>

      <div className="card-body">
        {!paperId ? (
          <div className="empty-state" style={{ padding: "32px 12px" }}>
            <p>Select a paper or question to preview its original page.</p>
          </div>
        ) : loading ? (
          <div className="page-viewer-frame" style={{ alignItems: "center" }}>
            <div style={{ textAlign: "center", color: "var(--text-secondary)" }}>
              <div className="spinner" style={{ margin: "0 auto 8px" }} />
              <div>Rendering page {pageNumber}...</div>
            </div>
          </div>
        ) : error ? (
          <div className="alert alert-error" style={{ marginBottom: 0 }}>
            {error}
          </div>
        ) : (
          <div className="page-viewer-frame">
            {imgUrl && (
              <img
                src={imgUrl}
                alt={`Original question paper page ${pageNumber}`}
              />
            )}
          </div>
        )}
      </div>
    </div>
  );
}
