import React from "react";

const STATUS_CLASS_MAP = {
  Uploaded: "status-uploaded",
  Processing: "status-processing",
  "In review": "status-review",
  Approved: "status-approved",
  Rejected: "status-rejected",
};

export default function StatusBadge({ status }) {
  const className = STATUS_CLASS_MAP[status] || "status-uploaded";
  return <span className={`status-badge ${className}`}>{status}</span>;
}
