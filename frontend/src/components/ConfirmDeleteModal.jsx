import React from "react";
import StatusBadge from "./StatusBadge";

export function getDeleteEligibility(paper, user) {
  if (!paper || !user) {
    return { canDelete: false, reason: "Not authorized to delete papers." };
  }

  if (user.role === "HOD") {
    return {
      canDelete: false,
      reason: "HOD accounts are not permitted to delete uploaded papers.",
    };
  }

  if (user.role === "Teacher") {
    if (paper.uploaded_by !== user.id) {
      return {
        canDelete: false,
        reason: "You can only delete question papers that you uploaded.",
      };
    }
    if (paper.status !== "Uploaded") {
      return {
        canDelete: false,
        reason: `Cannot delete while status is '${paper.status}'. Teachers can only delete papers in 'Uploaded' status.`,
      };
    }
    return { canDelete: true, reason: "" };
  }

  if (["School Admin", "Platform Admin"].includes(user.role)) {
    if (["Processing", "In review", "Approved"].includes(paper.status)) {
      return {
        canDelete: false,
        reason: `Cannot delete a question paper while its status is '${paper.status}'.`,
      };
    }
    return { canDelete: true, reason: "" };
  }

  return { canDelete: false, reason: "Not authorized to delete papers." };
}

export function TrashIcon() {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <polyline points="3 6 5 6 21 6" />
      <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
      <path d="M10 11v6" />
      <path d="M14 11v6" />
      <path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2" />
    </svg>
  );
}

export default function ConfirmDeleteModal({
  paper,
  deleting = false,
  onCancel,
  onConfirm,
}) {
  if (!paper) return null;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <div className="modal-panel" style={{ maxWidth: 480 }}>
        <div className="modal-header">
          <h3>Delete Question Paper</h3>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={deleting}
            onClick={onCancel}
          >
            Close
          </button>
        </div>

        <div className="modal-body">
          <p style={{ marginTop: 0, fontSize: 15, fontWeight: 500 }}>
            Are you sure you want to delete this question paper?
          </p>

          <div
            style={{
              background: "#f8fafc",
              border: "1px solid var(--border-color)",
              borderRadius: "var(--radius-sm)",
              padding: "12px 14px",
              fontSize: 13.5,
              display: "grid",
              gap: 6,
            }}
          >
            <div>
              <strong>Paper:</strong> #{paper.id} — {paper.original_filename}
            </div>
            <div>
              <strong>Class &amp; Subject:</strong> {paper.class_name} •{" "}
              {paper.subject}
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <strong>Status:</strong> <StatusBadge status={paper.status} />
            </div>
          </div>

          <p
            style={{
              marginTop: 12,
              marginBottom: 0,
              fontSize: 12.5,
              color: "var(--danger)",
            }}
          >
            This permanently deletes the uploaded file from storage and removes
            its database record.
          </p>
        </div>

        <div className="modal-footer">
          <button
            type="button"
            className="btn btn-secondary"
            disabled={deleting}
            onClick={onCancel}
          >
            Cancel
          </button>
          <button
            type="button"
            className="btn"
            style={{
              backgroundColor: "var(--danger)",
              color: "#ffffff",
            }}
            disabled={deleting}
            onClick={() => onConfirm(paper)}
          >
            {deleting ? "Deleting..." : "Confirm Delete"}
          </button>
        </div>
      </div>
    </div>
  );
}
