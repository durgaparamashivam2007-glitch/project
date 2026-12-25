import React from "react";

export const CLASS_10_SUBJECTS = [
  "Tamil",
  "English",
  "Mathematics",
  "Science",
  "Social Science",
];

/**
 * Reusable Class / Dynamic Class-12 Group / Subject selector.
 * - Class 10: Hides group selection, shows common Tamil Nadu State Board subjects.
 * - Class 12: Shows ONLY active groups & active subjects configured by the teacher's School Admin.
 * - Changing Class or Group immediately clears dependent selections via onChange callbacks.
 */
export default function ClassGroupSubjectFields({
  className,
  groupId,
  subject,
  subjectId,
  groups = [],
  groupsLoading = false,
  onClassChange,
  onGroupChange,
  onSubjectChange,
  classLabel = "Class",
  groupLabel = "Academic Group (Class 12)",
  subjectLabel = "Subject",
}) {
  const isClass12 = className === "Class 12";
  const activeGroups = (groups || []).filter((g) => g.is_active !== false);
  const selectedGroup = isClass12
    ? activeGroups.find((g) => String(g.id) === String(groupId)) || null
    : null;
  const activeGroupSubjects = selectedGroup
    ? (selectedGroup.subjects || []).filter((s) => s.is_active !== false)
    : [];

  return (
    <>
      <div className="form-group">
        <label>{classLabel} *</label>
        <select
          className="form-control"
          value={className}
          onChange={(e) => onClassChange(e.target.value)}
        >
          <option value="Class 10">Class 10</option>
          <option value="Class 12">Class 12</option>
        </select>
      </div>

      {isClass12 && (
        <div className="form-group">
          <label>{groupLabel} *</label>
          {groupsLoading ? (
            <div style={{ fontSize: 13, color: "#64748b", padding: "8px 0" }}>
              Loading school Class 12 groups...
            </div>
          ) : activeGroups.length === 0 ? (
            <div
              className="alert alert-error"
              role="alert"
              style={{ margin: 0, fontSize: 12.5, padding: "8px 10px" }}
            >
              No active Class 12 groups have been configured for your school yet.
              Please ask your <strong>School Admin</strong> to add groups and subjects
              under <strong>Class &amp; Group Management</strong>.
            </div>
          ) : (
            <select
              className="form-control"
              required
              value={groupId || ""}
              onChange={(e) => {
                const chosen =
                  activeGroups.find((g) => String(g.id) === e.target.value) || null;
                onGroupChange(chosen);
              }}
            >
              <option value="">-- Select Class 12 Group --</option>
              {activeGroups.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.group_name} ({g.group_code})
                </option>
              ))}
            </select>
          )}
        </div>
      )}

      <div className="form-group">
        <label>{subjectLabel} *</label>
        {!isClass12 ? (
          <select
            className="form-control"
            required
            value={subject || ""}
            onChange={(e) => onSubjectChange({ name: e.target.value, id: null })}
          >
            <option value="">-- Select Subject --</option>
            {CLASS_10_SUBJECTS.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        ) : !selectedGroup ? (
          <select className="form-control" disabled value="">
            <option value="">Select a Class 12 group first</option>
          </select>
        ) : activeGroupSubjects.length === 0 ? (
          <div style={{ fontSize: 12.5, color: "#b91c1c", padding: "8px 0" }}>
            No active subjects assigned to this group. Ask your School Admin to add subjects.
          </div>
        ) : (
          <select
            className="form-control"
            required
            value={subjectId || (subject ? `name:${subject}` : "")}
            onChange={(e) => {
              const found =
                activeGroupSubjects.find((s) => String(s.id) === e.target.value) ||
                null;
              onSubjectChange(
                found ? { name: found.subject_name, id: found.id } : { name: "", id: null }
              );
            }}
          >
            <option value="">-- Select Subject --</option>
            {activeGroupSubjects.map((s) => (
              <option key={s.id} value={s.id}>
                {s.subject_name}
                {s.subject_code ? ` (${s.subject_code})` : ""}
              </option>
            ))}
          </select>
        )}
      </div>
    </>
  );
}
