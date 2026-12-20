import React, { useEffect, useState } from "react";
import { formatDateTime } from "../../components/PaperDetailsModal";
import { useAuth } from "../../context/AuthContext";
import { createUser, fetchUsers, updateUser } from "../../services/api";

const SCHOOL_MANAGED_ROLES = ["Teacher", "HOD"];

export default function SchoolUsersPage() {
  const { user } = useAuth();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    role: "Teacher",
  });

  async function loadUsers() {
    setLoading(true);
    setError("");
    try {
      const data = await fetchUsers();
      setUsers(data || []);
    } catch (err) {
      setError(err.message || "Failed to load school users.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadUsers();
  }, []);

  async function handleCreate(e) {
    e.preventDefault();
    setError("");
    setSuccess("");

    if (!form.name.trim() || !form.email.trim() || form.password.length < 6) {
      setError(
        "Name, valid email, and password (minimum 6 characters) are required."
      );
      return;
    }

    setSubmitting(true);
    try {
      const created = await createUser({
        name: form.name.trim(),
        email: form.email.trim(),
        password: form.password,
        role: form.role,
        school_id: user?.school_id,
      });
      setSuccess(
        `Added ${created.role} account '${created.name}' to your school.`
      );
      setForm({ name: "", email: "", password: "", role: "Teacher" });
      await loadUsers();
    } catch (err) {
      setError(err.message || "Failed to add user.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSwitchRole(targetUser) {
    const nextRole = targetUser.role === "Teacher" ? "HOD" : "Teacher";
    setError("");
    setSuccess("");
    try {
      const updated = await updateUser(targetUser.id, { role: nextRole });
      setSuccess(`Updated '${updated.name}' to ${updated.role}.`);
      setUsers((prev) =>
        prev.map((u) => (u.id === updated.id ? updated : u))
      );
    } catch (err) {
      setError(err.message || "Failed to update role.");
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Manage Teachers &amp; HODs</h1>
          <p>
            Create and manage Teacher and HOD accounts exclusively within{" "}
            <strong>{user?.school_name || "your school"}</strong>.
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
          <h2>Add Teacher or HOD</h2>
        </div>
        <form className="card-body" onSubmit={handleCreate}>
          <div className="form-grid">
            <div className="form-group">
              <label htmlFor="s-user-name">Full Name</label>
              <input
                id="s-user-name"
                type="text"
                className="form-control"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="e.g. Anitha Raman"
                disabled={submitting}
              />
            </div>

            <div className="form-group">
              <label htmlFor="s-user-email">Email Address</label>
              <input
                id="s-user-email"
                type="email"
                className="form-control"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                placeholder="faculty@school.edu.in"
                disabled={submitting}
              />
            </div>

            <div className="form-group">
              <label htmlFor="s-user-role">Role</label>
              <select
                id="s-user-role"
                className="form-control"
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
                disabled={submitting}
              >
                {SCHOOL_MANAGED_ROLES.map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="s-user-password">Initial Password</label>
              <input
                id="s-user-password"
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
            {submitting ? "Adding Account..." : "Add School Account"}
          </button>
        </form>
      </div>

      <div className="card">
        <div className="card-header">
          <h2>School Accounts ({users.length})</h2>
        </div>
        {loading ? (
          <div className="empty-state">
            <div className="spinner" style={{ margin: "0 auto 10px" }} />
            <p>Loading school users...</p>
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
                  <th>Created At</th>
                  <th>Actions</th>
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
                    <td>{formatDateTime(u.created_at)}</td>
                    <td>
                      {u.role === "Teacher" || u.role === "HOD" ? (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleSwitchRole(u)}
                        >
                          Switch to {u.role === "Teacher" ? "HOD" : "Teacher"}
                        </button>
                      ) : (
                        <span style={{ color: "var(--text-muted)", fontSize: 12 }}>
                          School Admin
                        </span>
                      )}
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
