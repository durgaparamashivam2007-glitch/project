import React, { useEffect, useState } from "react";
import {
  addGroupSubject,
  createSchoolGroup,
  deleteGroupSubject,
  deleteSchoolGroup,
  fetchSchoolGroups,
  updateGroupSubject,
  updateSchoolGroup,
} from "../../services/api";

export default function ClassGroupManagementPage() {
  const [groups, setGroups] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Create group form
  const [groupName, setGroupName] = useState("");
  const [groupCode, setGroupCode] = useState("");
  const [description, setDescription] = useState("");
  const [draftSubjects, setDraftSubjects] = useState([
    { subject_name: "", subject_code: "" },
  ]);
  const [creating, setCreating] = useState(false);

  // Edit group modal/inline state
  const [editingGroupId, setEditingGroupId] = useState(null);
  const [editGroupName, setEditGroupName] = useState("");
  const [editGroupCode, setEditGroupCode] = useState("");
  const [editGroupDesc, setEditGroupDesc] = useState("");

  // Per-group add subject state
  const [newSubjName, setNewSubjName] = useState({});
  const [newSubjCode, setNewSubjCode] = useState({});

  // Edit subject state
  const [editingSubj, setEditingSubj] = useState(null);

  async function loadGroups() {
    setLoading(true);
    setError("");
    try {
      const list = await fetchSchoolGroups({ class_name: "Class 12" });
      setGroups(list || []);
    } catch (err) {
      setError(err.message || "Failed to load Class 12 groups.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadGroups();
  }, []);

  async function handleCreateGroup(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    if (!groupName.trim() || !groupCode.trim()) {
      setError("Group name and group code are required.");
      return;
    }
    const rawEntries = draftSubjects.filter((s) => s.subject_name.trim().length > 0);
    const combinedRow = rawEntries.find(
      (s) => s.subject_name.includes(",") || s.subject_name.includes("\n")
    );
    if (combinedRow) {
      setError(
        `Please enter only ONE subject per row (found multiple in "${combinedRow.subject_name.trim()}"). Use "+ Add Another Subject" to add each subject separately.`
      );
      return;
    }

    const cleanSubjects = rawEntries
      .map((s) => ({
        subject_name: s.subject_name.trim(),
        subject_code: s.subject_code.trim(),
        is_active: true,
      }))
      .filter((s) => s.subject_name.length >= 2);

    setCreating(true);
    try {
      const created = await createSchoolGroup({
        class_name: "Class 12",
        group_name: groupName.trim(),
        group_code: groupCode.trim().toUpperCase(),
        description: description.trim(),
        is_active: true,
        subjects: cleanSubjects,
      });
      setGroups((prev) => [...prev, created]);
      setGroupName("");
      setGroupCode("");
      setDescription("");
      setDraftSubjects([{ subject_name: "", subject_code: "" }]);
      setSuccess(
        `Created Class 12 group '${created.group_name}' (${created.group_code}) with ${created.subject_count} subject(s).`
      );
    } catch (err) {
      setError(err.message || "Failed to create group.");
    } finally {
      setCreating(false);
    }
  }

  function startEditGroup(g) {
    setEditingGroupId(g.id);
    setEditGroupName(g.group_name);
    setEditGroupCode(g.group_code);
    setEditGroupDesc(g.description || "");
  }

  async function handleSaveGroupEdit(groupId) {
    setError("");
    setSuccess("");
    try {
      const updated = await updateSchoolGroup(groupId, {
        group_name: editGroupName.trim(),
        group_code: editGroupCode.trim().toUpperCase(),
        description: editGroupDesc.trim(),
      });
      setGroups((prev) => prev.map((g) => (g.id === updated.id ? updated : g)));
      setEditingGroupId(null);
      setSuccess(`Updated group '${updated.group_name}'.`);
    } catch (err) {
      setError(err.message || "Failed to update group.");
    }
  }

  async function handleToggleGroupActive(g) {
    const actionLabel = g.is_active ? "deactivate" : "activate";
    if (
      !window.confirm(
        `Are you sure you want to ${actionLabel} group "${g.group_name}"?` +
          (g.is_active
            ? " Inactive groups will be hidden from Teachers, while historical papers remain preserved."
            : "")
      )
    ) {
      return;
    }
    setError("");
    setSuccess("");
    try {
      const updated = await updateSchoolGroup(g.id, { is_active: !g.is_active });
      setGroups((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setSuccess(
        `Group '${updated.group_name}' is now ${updated.is_active ? "Active" : "Inactive"}.`
      );
    } catch (err) {
      setError(err.message || "Failed to update group status.");
    }
  }

  async function handleDeleteGroup(g) {
    if (
      !window.confirm(
        `Delete unused group "${g.group_name}"? Groups linked to syllabuses, blueprints, or papers cannot be deleted.`
      )
    ) {
      return;
    }
    setError("");
    setSuccess("");
    try {
      await deleteSchoolGroup(g.id);
      setGroups((prev) => prev.filter((x) => x.id !== g.id));
      setSuccess(`Deleted group '${g.group_name}'.`);
    } catch (err) {
      setError(err.message || "Could not delete group.");
    }
  }

  async function handleAddSubject(groupId) {
    const sName = (newSubjName[groupId] || "").trim();
    const sCode = (newSubjCode[groupId] || "").trim();
    if (!sName) {
      setError("Please enter a subject name.");
      return;
    }
    if (sName.includes(",") || sName.includes("\n")) {
      setError(
        "Please enter only ONE subject at a time (do not combine multiple subjects with commas). Click 'Add Subject' separately for each subject."
      );
      return;
    }
    setError("");
    setSuccess("");
    try {
      const updated = await addGroupSubject(groupId, {
        subject_name: sName,
        subject_code: sCode,
        is_active: true,
      });
      setGroups((prev) => prev.map((g) => (g.id === updated.id ? updated : g)));
      setNewSubjName((prev) => ({ ...prev, [groupId]: "" }));
      setNewSubjCode((prev) => ({ ...prev, [groupId]: "" }));
      setSuccess(`Added subject '${sName}' to '${updated.group_name}'.`);
    } catch (err) {
      setError(err.message || "Failed to add subject.");
    }
  }

  async function handleToggleSubjectActive(g, s) {
    const actionLabel = s.is_active ? "deactivate" : "activate";
    if (!window.confirm(`Confirm: ${actionLabel} subject "${s.subject_name}"?`)) {
      return;
    }
    setError("");
    setSuccess("");
    try {
      const updated = await updateGroupSubject(g.id, s.id, {
        is_active: !s.is_active,
      });
      setGroups((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setSuccess(
        `Subject '${s.subject_name}' is now ${!s.is_active ? "Active" : "Inactive"}.`
      );
    } catch (err) {
      setError(err.message || "Failed to update subject status.");
    }
  }

  async function handleSaveSubjectEdit() {
    if (!editingSubj) return;
    const cleanedName = (editingSubj.subject_name || "").trim();
    if (!cleanedName || cleanedName.length < 2) {
      setError("Subject name must be at least 2 characters.");
      return;
    }
    if (cleanedName.includes(",") || cleanedName.includes("\n")) {
      setError(
        "Please keep only ONE subject per row (do not combine multiple subjects with commas)."
      );
      return;
    }
    setError("");
    setSuccess("");
    try {
      const updated = await updateGroupSubject(editingSubj.group_id, editingSubj.id, {
        subject_name: cleanedName,
        subject_code: (editingSubj.subject_code || "").trim().toUpperCase(),
      });
      setGroups((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setEditingSubj(null);
      setSuccess("Subject updated successfully.");
    } catch (err) {
      setError(err.message || "Failed to update subject.");
    }
  }

  async function handleRemoveSubject(g, s) {
    if (
      !window.confirm(
        `Remove subject "${s.subject_name}" from "${g.group_name}"? Subjects linked to syllabuses/blueprints/papers cannot be removed.`
      )
    ) {
      return;
    }
    setError("");
    setSuccess("");
    try {
      const updated = await deleteGroupSubject(g.id, s.id);
      setGroups((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setSuccess(`Removed subject '${s.subject_name}'.`);
    } catch (err) {
      setError(err.message || "Could not remove subject.");
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Class &amp; Group Management (Class 12)</h1>
          <p>
            Configure the flexible Class 12 academic groups and subject combinations
            offered by your school. Teachers only see active groups and subjects
            configured here. (Class 10 uses the standard common subjects automatically.)
          </p>
        </div>
      </div>

      {error && (
        <div
          className="alert alert-error"
          style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10 }}
        >
          <span>{error}</span>
          <button type="button" className="btn btn-secondary btn-sm" onClick={loadGroups}>
            Retry
          </button>
        </div>
      )}
      {success && <div className="alert alert-success">{success}</div>}

      {/* Create New Group */}
      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <h2>Create New Class 12 Group</h2>
        </div>
        <div className="card-body">
          <form onSubmit={handleCreateGroup}>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
                gap: 12,
              }}
            >
              <div className="form-group">
                <label>Group Name *</label>
                <input
                  type="text"
                  className="form-control"
                  required
                  placeholder="e.g. Bio-Maths / Computer Science / Commerce"
                  value={groupName}
                  onChange={(e) => setGroupName(e.target.value)}
                />
              </div>
              <div className="form-group">
                <label>Group Code *</label>
                <input
                  type="text"
                  className="form-control"
                  required
                  placeholder="e.g. G101, MPCB, COM-CA"
                  value={groupCode}
                  onChange={(e) => setGroupCode(e.target.value)}
                />
              </div>
              <div className="form-group">
                <label>Description (optional)</label>
                <input
                  type="text"
                  className="form-control"
                  placeholder="Optional stream description"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                />
              </div>
            </div>

            <div style={{ marginTop: 6, marginBottom: 12 }}>
              <label style={{ fontWeight: 600, display: "block", marginBottom: 6 }}>
                Subjects in this Group
              </label>
              {draftSubjects.map((s, idx) => (
                <div
                  key={idx}
                  style={{
                    display: "grid",
                    gridTemplateColumns: "2fr 1fr auto",
                    gap: 8,
                    marginBottom: 8,
                  }}
                >
                  <input
                    className="form-control"
                    placeholder="One subject name (e.g. Physics)"
                    value={s.subject_name}
                    onChange={(e) =>
                      setDraftSubjects((prev) =>
                        prev.map((x, i) =>
                          i === idx ? { ...x, subject_name: e.target.value } : x
                        )
                      )
                    }
                  />
                  <input
                    className="form-control"
                    placeholder="Code (e.g. PHY)"
                    value={s.subject_code}
                    onChange={(e) =>
                      setDraftSubjects((prev) =>
                        prev.map((x, i) =>
                          i === idx ? { ...x, subject_code: e.target.value } : x
                        )
                      )
                    }
                  />
                  <button
                    type="button"
                    className="btn btn-secondary"
                    disabled={draftSubjects.length <= 1}
                    onClick={() =>
                      setDraftSubjects((prev) => prev.filter((_, i) => i !== idx))
                    }
                  >
                    ×
                  </button>
                </div>
              ))}
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() =>
                  setDraftSubjects((prev) => [
                    ...prev,
                    { subject_name: "", subject_code: "" },
                  ])
                }
              >
                + Add Another Subject
              </button>
              <div style={{ fontSize: 12, color: "#64748b", marginTop: 6 }}>
                Enter <strong>one subject per row</strong> (do not combine subjects with commas).
              </div>
            </div>

            <button type="submit" className="btn btn-primary" disabled={creating}>
              {creating ? "Saving Group..." : "Save Group"}
            </button>
          </form>
        </div>
      </div>

      {/* Configured Groups */}
      <div className="card">
        <div className="card-header">
          <h2>Configured Class 12 Groups ({groups.length})</h2>
        </div>
        <div className="card-body">
          {loading ? (
            <div>Loading groups...</div>
          ) : groups.length === 0 ? (
            <div className="empty-state">
              <p>
                No Class 12 groups have been configured for your school yet. Create your
                first academic group above.
              </p>
            </div>
          ) : (
            <div style={{ display: "grid", gap: 16 }}>
              {groups.map((g) => (
                <div
                  key={g.id}
                  style={{
                    border: `1px solid ${g.is_active ? "#cbd5e1" : "#fecaca"}`,
                    borderRadius: 10,
                    padding: 16,
                    background: g.is_active ? "#ffffff" : "#fef2f2",
                  }}
                >
                  {editingGroupId === g.id ? (
                    <div
                      style={{
                        display: "grid",
                        gridTemplateColumns: "1.5fr 1fr 1.5fr auto auto",
                        gap: 8,
                        marginBottom: 12,
                      }}
                    >
                      <input
                        className="form-control"
                        value={editGroupName}
                        onChange={(e) => setEditGroupName(e.target.value)}
                      />
                      <input
                        className="form-control"
                        value={editGroupCode}
                        onChange={(e) => setEditGroupCode(e.target.value)}
                      />
                      <input
                        className="form-control"
                        value={editGroupDesc}
                        placeholder="Description"
                        onChange={(e) => setEditGroupDesc(e.target.value)}
                      />
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => handleSaveGroupEdit(g.id)}
                      >
                        Save
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => setEditingGroupId(null)}
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "flex-start",
                        flexWrap: "wrap",
                        gap: 10,
                        marginBottom: 12,
                      }}
                    >
                      <div>
                        <h3 style={{ margin: 0 }}>
                          {g.group_name}{" "}
                          <span className="status-badge" style={{ marginLeft: 6 }}>
                            {g.group_code}
                          </span>{" "}
                          <span
                            className={`status-badge ${
                              g.is_active ? "status-approved" : "status-rejected"
                            }`}
                          >
                            {g.is_active ? "Active" : "Inactive"}
                          </span>
                        </h3>
                        <div style={{ fontSize: 12.5, color: "#475569", marginTop: 4 }}>
                          {g.description && <span>{g.description} • </span>}
                          <strong>{g.subject_count}</strong> total subject(s) (
                          {g.active_subject_count} active)
                          {g.usage?.total > 0 && (
                            <span>
                              {" "}
                              • Linked to {g.usage.syllabuses} syllabus(es),{" "}
                              {g.usage.blueprints} blueprint(s),{" "}
                              {g.usage.generated_papers} paper(s)
                            </span>
                          )}
                        </div>
                      </div>
                      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => startEditGroup(g)}
                        >
                          Edit Group
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleToggleGroupActive(g)}
                        >
                          {g.is_active ? "Deactivate" : "Activate"}
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger-outline btn-sm"
                          disabled={g.usage?.total > 0}
                          title={
                            g.usage?.total > 0
                              ? "In use by academic records — deactivate instead"
                              : "Delete unused group"
                          }
                          onClick={() => handleDeleteGroup(g)}
                        >
                          Delete
                        </button>
                      </div>
                    </div>
                  )}

                  {/* Group Subjects Table */}
                  <div className="table-responsive" style={{ marginBottom: 10 }}>
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Subject Name</th>
                          <th>Code</th>
                          <th>Status</th>
                          <th>Usage</th>
                          <th>Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {g.subjects.length === 0 ? (
                          <tr>
                            <td colSpan={5} style={{ color: "#64748b" }}>
                              No subjects added to this group yet.
                            </td>
                          </tr>
                        ) : (
                          g.subjects.map((s) => (
                            <tr key={s.id}>
                              <td>
                                {editingSubj?.id === s.id ? (
                                  <input
                                    className="form-control"
                                    value={editingSubj.subject_name}
                                    onChange={(e) =>
                                      setEditingSubj({
                                        ...editingSubj,
                                        subject_name: e.target.value,
                                      })
                                    }
                                  />
                                ) : (
                                  <strong>{s.subject_name}</strong>
                                )}
                              </td>
                              <td>
                                {editingSubj?.id === s.id ? (
                                  <input
                                    className="form-control"
                                    value={editingSubj.subject_code}
                                    onChange={(e) =>
                                      setEditingSubj({
                                        ...editingSubj,
                                        subject_code: e.target.value,
                                      })
                                    }
                                  />
                                ) : (
                                  s.subject_code || "—"
                                )}
                              </td>
                              <td>
                                <span
                                  className={`status-badge ${
                                    s.is_active ? "status-approved" : "status-rejected"
                                  }`}
                                >
                                  {s.is_active ? "Active" : "Inactive"}
                                </span>
                              </td>
                              <td style={{ fontSize: 12 }}>
                                {s.usage?.total || 0} record(s)
                              </td>
                              <td>
                                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                                  {editingSubj?.id === s.id ? (
                                    <>
                                      <button
                                        type="button"
                                        className="btn btn-primary btn-sm"
                                        onClick={handleSaveSubjectEdit}
                                      >
                                        Save
                                      </button>
                                      <button
                                        type="button"
                                        className="btn btn-secondary btn-sm"
                                        onClick={() => setEditingSubj(null)}
                                      >
                                        Cancel
                                      </button>
                                    </>
                                  ) : (
                                    <>
                                      <button
                                        type="button"
                                        className="btn btn-secondary btn-sm"
                                        onClick={() => setEditingSubj({ ...s })}
                                      >
                                        Edit
                                      </button>
                                      <button
                                        type="button"
                                        className="btn btn-secondary btn-sm"
                                        onClick={() => handleToggleSubjectActive(g, s)}
                                      >
                                        {s.is_active ? "Deactivate" : "Activate"}
                                      </button>
                                      <button
                                        type="button"
                                        className="btn btn-danger-outline btn-sm"
                                        disabled={s.usage?.total > 0}
                                        title={
                                          s.usage?.total > 0
                                            ? "In use — deactivate instead"
                                            : "Remove subject"
                                        }
                                        onClick={() => handleRemoveSubject(g, s)}
                                      >
                                        Remove
                                      </button>
                                    </>
                                  )}
                                </div>
                              </td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>

                  {/* Quick Add Subject to Group */}
                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns: "2fr 1fr auto",
                      gap: 8,
                    }}
                  >
                    <input
                      className="form-control"
                      placeholder="Add ONE subject name (e.g. Economics)..."
                      value={newSubjName[g.id] || ""}
                      onChange={(e) =>
                        setNewSubjName((prev) => ({ ...prev, [g.id]: e.target.value }))
                      }
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          e.preventDefault();
                          handleAddSubject(g.id);
                        }
                      }}
                    />
                    <input
                      className="form-control"
                      placeholder="Code (optional)"
                      value={newSubjCode[g.id] || ""}
                      onChange={(e) =>
                        setNewSubjCode((prev) => ({ ...prev, [g.id]: e.target.value }))
                      }
                    />
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => handleAddSubject(g.id)}
                    >
                      + Add Subject
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
