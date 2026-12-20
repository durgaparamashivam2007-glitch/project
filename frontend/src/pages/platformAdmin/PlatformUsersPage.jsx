import React, { useEffect, useState } from "react";
import { formatDateTime } from "../../components/PaperDetailsModal";
import { createUser, fetchSchools, fetchUsers } from "../../services/api";

const ALL_ROLES = ["Platform Admin", "School Admin", "Teacher", "HOD"];

export default function PlatformUsersPage() {
  const [users, setUsers] = useState([]);
  const [schools, setSchools] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    role: "School Admin",
    school_id: "",
  });

  async function loadData() {
    setLoading(true);
    setError("");
    try {
      const [userList, schoolList] = await Promise.all([
        fetchUsers(),
        fetchSchools(),
      ]);
      setUsers(userList || []);
      setSchools(schoolList || []);
      setForm((prev) => ({
        ...prev,
        school_id:
          prev.school_id || (schoolList[0] ? String(schoolList[0].id) : ""),
      }));
    } catch (err) {
      setError(err.message || "Failed to load platform users.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  async function handleCreateUser(e) {
    e.preventDefault();
    setError("");
    setSuccess("");

    if (!form.name.trim() || !form.email.trim() || form.password.length < 6) {
      setError(
        "Name, valid email, and password (minimum 6 characters) are required."
      );
      return;
    }

    if (form.role !== "Platform Admin" && !form.school_id) {
      setError("Please assign a participating school for this role.");
      return;
    }

    setSubmitting(true);
    try {
      const created = await createUser({
        name: form.name.trim(),
        email: form.email.trim(),
        password: form.password,
        role: form.role,
        school_id:
          form.role === "Platform Admin" ? null : Number(form.school_id),
      });
      setSuccess(
        `Created account for '${created.name}' (${created.role}).`
      );
      setForm((prev) => ({ ...prev, name: "", email: "", password: "" }));
      await loadData();
    } catch (err) {
      setError(err.message || "Failed to create user.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Manage Platform Users</h1>
          <p>
            Create and audit user accounts across Platform Admin, School Admin,
            Teacher, and HOD roles.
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
          <h2>Create Platform User</h2>
        </div>
        <form className="card-body" onSubmit={handleCreateUser}>
          <div className="form-grid">
            <div className="form-group">
              <label htmlFor="p-user-name">Full Name</label>
              <input
                id="p-user-name"
                type="text"
                className="form-control"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="e.g. Dr. Meena Sundaram"
                disabled={submitting}
              />
            </div>

            <div className="form-group">
              <label htmlFor="p-user-email">Email Address</label>
              <input
                id="p-user-email"
                type="email"
                className="form-control"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                placeholder="user@school.edu.in"
                disabled={submitting}
              />
            </div>

            <div className="form-group">
              <label htmlFor="p-user-role">Role</label>
              <select
                id="p-user-role"
                className="form-control"
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
                disabled={submitting}
              >
                {ALL_ROLES.map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="p-user-school">Assigned School</label>
              <select
                id="p-user-school"
                className="form-control"
                value={form.role === "Platform Admin" ? "" : form.school_id}
                onChange={(e) => setForm({ ...form, school_id: e.target.value })}
                disabled={submitting || form.role === "Platform Admin"}
              >
                {form.role === "Platform Admin" ? (
                  <option value="">Platform-Wide (No single school)</option>
                ) : (
                  schools.map((s) => (
                    <option key={s.id} value={String(s.id)}>
                      {s.school_name}
                    </option>
                  ))
                )}
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="p-user-password">Initial Password</label>
              <input
                id="p-user-password"
                type="password"
                className="form-control"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                placeholder="Minimum 6 characters"
                disabled={submitting}
              />
            </div>
          </div>

          <button
            type="submit"
            className="btn btn-primary"
            disabled={submitting}
          >
            {submitting ? "Creating User..." : "Create User Account"}
          </button>
        </form>
      </div>

      <div className="card">
        <div className="card-header">
          <h2>All Platform Accounts ({users.length})</h2>
        </div>
        {loading ? (
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 10px" }} />
            <p>Loading users...</p>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Role</th>
                  <th>Assigned School</th>
                  <th>Created At</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td>#{u.id}</td>
                    <td>
                      <strong>{u.name}</strong>
                    </td>
                    <td>{u.email}</td>
                    <td>
                      <span className="role-badge">{u.role}</span>
                    </td>
                    <td>{u.school_name || "Platform-Wide"}</td>
                    <td>{formatDateTime(u.created_at)}</td>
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
