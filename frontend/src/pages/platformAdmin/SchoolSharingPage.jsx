import React, { useEffect, useState } from "react";
import { fetchSchools, updateSchoolSharing } from "../../services/api";

export default function SchoolSharingPage() {
  const [schools, setSchools] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busyId, setBusyId] = useState(null);

  async function loadSchools() {
    setLoading(true);
    setError("");
    try {
      const data = await fetchSchools();
      setSchools(data || []);
    } catch (err) {
      setError(err.message || "Failed to load school sharing policies.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadSchools();
  }, []);

  async function handleToggle(school) {
    setError("");
    setSuccess("");
    setBusyId(school.id);
    try {
      const updated = await updateSchoolSharing(
        school.id,
        !school.sharing_enabled
      );
      setSuccess(
        `Question sharing ${
          updated.sharing_enabled ? "enabled" : "disabled"
        } for '${updated.school_name}'.`
      );
      setSchools((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item))
      );
    } catch (err) {
      setError(err.message || "Failed to update sharing policy.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>School-Level Question Sharing</h1>
          <p>
            Control whether participating schools share approved question bank
            items with other opted-in schools while maintaining strict raw upload
            isolation.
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

      <div className="card">
        <div className="card-header">
          <h2>Participating School Sharing Policies</h2>
        </div>
        {loading ? (
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 10px" }} />
            <p>Loading sharing policies...</p>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>School ID</th>
                  <th>School Name</th>
                  <th>Sharing Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {schools.map((school) => (
                  <tr key={school.id}>
                    <td>#{school.id}</td>
                    <td>
                      <strong>{school.school_name}</strong>
                    </td>
                    <td>
                      <span
                        className={`status-badge ${
                          school.sharing_enabled
                            ? "status-approved"
                            : "status-uploaded"
                        }`}
                      >
                        {school.sharing_enabled ? "Sharing Enabled" : "Isolated Only"}
                      </span>
                    </td>
                    <td>
                      <button
                        type="button"
                        className={`btn btn-sm ${
                          school.sharing_enabled
                            ? "btn-danger-outline"
                            : "btn-primary"
                        }`}
                        disabled={busyId === school.id}
                        onClick={() => handleToggle(school)}
                      >
                        {busyId === school.id
                          ? "Updating..."
                          : school.sharing_enabled
                          ? "Disable Sharing"
                          : "Enable Sharing"}
                      </button>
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
