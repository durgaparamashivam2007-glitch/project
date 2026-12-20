import React from "react";
import StatusBadge from "./StatusBadge";

const WORKFLOW_SEQUENCE = [
  "Uploaded",
  "Processing",
  "In review",
  "Approved",
  "Rejected",
];

export function formatFileSize(bytes) {
  if (bytes === undefined || bytes === null) return "-";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatDateTime(isoString) {
  if (!isoString) return "-";
  const dt = new Date(isoString);
  if (Number.isNaN(dt.getTime())) return isoString;
  return dt.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function PaperDetailsModal({ paper, onClose, onDownload }) {
  if (!paper) return null;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <div className="modal-panel">
        <div className="modal-header">
          <h3>Question Paper Details</h3>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onClose}
          >
            Close
          </button>
        </div>

        <div className="modal-body">
          <div className="detail-grid">
            <div>
              <div className="detail-item-label">Paper ID</div>
              <div className="detail-item-value">#{paper.id}</div>
            </div>
            <div>
              <div className="detail-item-label">Current Status</div>
              <div className="detail-item-value">
                <StatusBadge status={paper.status} />
              </div>
            </div>
            <div>
              <div className="detail-item-label">Paper Name</div>
              <div className="detail-item-value">{paper.original_filename}</div>
            </div>
            <div>
              <div className="detail-item-label">Board</div>
              <div className="detail-item-value">{paper.board_name}</div>
            </div>
            <div>
              <div className="detail-item-label">Class &amp; Medium</div>
              <div className="detail-item-value">
                {paper.class_name} • {paper.medium}
              </div>
            </div>
            <div>
              <div className="detail-item-label">Subject</div>
              <div className="detail-item-value">{paper.subject}</div>
            </div>
            <div>
              <div className="detail-item-label">Academic Year</div>
              <div className="detail-item-value">{paper.academic_year}</div>
            </div>
            <div>
              <div className="detail-item-label">Examination Type</div>
              <div className="detail-item-value">{paper.examination_type}</div>
            </div>
            <div>
              <div className="detail-item-label">Participating School</div>
              <div className="detail-item-value">{paper.school_name}</div>
            </div>
            <div>
              <div className="detail-item-label">Uploaded By</div>
              <div className="detail-item-value">{paper.uploaded_by_name}</div>
            </div>
            <div>
              <div className="detail-item-label">File Type &amp; Size</div>
              <div className="detail-item-value">
                {paper.file_type} • {formatFileSize(paper.file_size)}
              </div>
            </div>
            <div>
              <div className="detail-item-label">Upload Date</div>
              <div className="detail-item-value">
                {formatDateTime(paper.uploaded_at)}
              </div>
            </div>
          </div>

          <div className="status-steps">
            {WORKFLOW_SEQUENCE.map((step, index) => (
              <span
                key={step}
                className={`status-step ${
                  paper.status === step ? "current" : ""
                }`}
              >
                {index + 1}. {step}
              </span>
            ))}
          </div>
        </div>

        <div className="modal-footer">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={onClose}
          >
            Close
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => onDownload(paper)}
          >
            Download File
          </button>
        </div>
      </div>
    </div>
  );
}
