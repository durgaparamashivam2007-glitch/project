import React, { useEffect, useState } from "react";
import { formatDateTime } from "../../components/PaperDetailsModal";
import { createSchool, fetchSchools, updateSchool } from "../../services/api";

export default function ManageSchoolsPage() {
  const [schools, setSchools] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [newSchoolName, setNewSchoolName] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [editingId, setEditingId] = useState(null);
  const [editingName, setEditingName] = useState("");

  async function loadSchools() {
    setLoading(true);
    setError("");
    try {
      const data = await fetchSchools();
      setSchools(data || []);
    } catch (err) {
      setError(err.message || "Failed to load schools.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadSchools();
  }, []);

  async function handleCreate(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    if (newSchoolName.trim().length < 3) {
      setError("School name must be at least 3 characters.");
      return;
    }

    setSubmitting(true);
    try {
      const created = await createSchool(newSchoolName.trim());
      setSuccess(`Registered school '${created.school_name}'.`);
      setNewSchoolName("");
      await loadSchools();
    } catch (err) {
      setError(err.message || "Unable to register school.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSaveEdit(schoolId) {
    setError("");
    setSuccess("");
    if (editingName.trim().length < 3) {
      setError("School name must be at least 3 characters.");
      return;
    }

    try {
      const updated = await updateSchool(schoolId, editingName.trim());
      setSuccess(`Updated school name to '${updated.school_name}'.`);
      setEditingId(null);
      setEditingName("");
      await loadSchools();
    } catch (err) {
      setError(err.message || "Unable to update school.");
    }
  }

  const limitReached = schools.length >= 3;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Manage Participating Schools</h1>
          <p>
            Register and maintain participating schools (platform limit: maximum 3
            schools).
          </p>
        </div>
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

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <h2>Register New School ({schools.length} / 3 Registered)</h2>
        </div>
        <form className="card-body" onSubmit={handleCreate}>
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
            <input
              type="text"
              className="form-control"
              style={{ flex: 1, minWidth: 260 }}
              placeholder={
                limitReached
                  ? "Maximum limit of 3 schools reached"
                  : "Enter full school name..."
              }
              value={newSchoolName}
              onChange={(e) => setNewSchoolName(e.target.value)}
              disabled={limitReached || submitting}
            />
            <button
              type="submit"
              className="btn btn-primary"
              disabled={limitReached || submitting}
            >
              {submitting ? "Registering..." : "Add School"}
            </button>
          </div>
        </form>
      </div>

      <div className="card">
        <div className="card-header">
          <h2>Participating Schools Directory</h2>
        </div>
        {loading ? (
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 10px" }} />
            <p>Loading schools...</p>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>School ID</th>
                  <th>School Name</th>
                  <th>Users</th>
                  <th>Uploaded Papers</th>
                  <th>Registered On</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {schools.map((school) => (
                  <tr key={school.id}>
                    <td>#{school.id}</td>
                    <td>
                      {editingId === school.id ? (
                        <input
                          type="text"
                          className="form-control"
                          value={editingName}
                          onChange={(e) => setEditingName(e.target.value)}
                        />
                      ) : (
                        <strong>{school.school_name}</strong>
                      )}
                    </td>
                    <td>{school.user_count}</td>
                    <td>{school.paper_count}</td>
                    <td>{formatDateTime(school.created_at)}</td>
                    <td>
                      <div className="table-actions">
                        {editingId === school.id ? (
                          <>
                            <button
                              type="button"
                              className="btn btn-primary btn-sm"
                              onClick={() => handleSaveEdit(school.id)}
                            >
                              Save
                            </button>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => setEditingId(null)}
                            >
                              Cancel
                            </button>
                          </>
                        ) : (
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => {
                              setEditingId(school.id);
                              setEditingName(school.school_name);
                            }}
                          >
                            Rename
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
