import React, { useEffect, useState } from "react";
import { formatDateTime } from "../components/PaperDetailsModal";
import { useAuth } from "../context/AuthContext";
import {
  changeMyPassword,
  fetchHealthStatus,
  requestEmailChange,
  updateMyProfile,
  verifyEmailChange,
} from "../services/api";

export default function SettingsPage() {
  const { user, updateUser } = useAuth();
  const [health, setHealth] = useState(null);
  const [healthError, setHealthError] = useState("");

  // Edit Profile state
  const [editingProfile, setEditingProfile] = useState(false);
  const [name, setName] = useState(user?.name || "");
  const [phone, setPhone] = useState(user?.phone_number || "");
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileMsg, setProfileMsg] = useState("");
  const [profileErr, setProfileErr] = useState("");

  // Change Password state
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [pwdSaving, setPwdSaving] = useState(false);
  const [pwdMsg, setPwdMsg] = useState("");
  const [pwdErr, setPwdErr] = useState("");

  // Email change state
  const [newEmail, setNewEmail] = useState("");
  const [emailPassword, setEmailPassword] = useState("");
  const [verifyToken, setVerifyToken] = useState("");
  const [devTokenHint, setDevTokenHint] = useState("");
  const [emailSaving, setEmailSaving] = useState(false);
  const [emailMsg, setEmailMsg] = useState("");
  const [emailErr, setEmailErr] = useState("");

  useEffect(() => {
    setName(user?.name || "");
    setPhone(user?.phone_number || "");
  }, [user]);

  useEffect(() => {
    fetchHealthStatus()
      .then((res) => setHealth(res))
      .catch((err) =>
        setHealthError(err.message || "Unable to reach backend health endpoint.")
      );
  }, []);

  async function handleSaveProfile(e) {
    e.preventDefault();
    setProfileMsg("");
    setProfileErr("");
    if (name.trim().length < 2) {
      setProfileErr("Full name must be at least 2 characters.");
      return;
    }
    setProfileSaving(true);
    try {
      const updated = await updateMyProfile({
        name: name.trim(),
        phone_number: phone.trim(),
      });
      updateUser(updated);
      setEditingProfile(false);
      setProfileMsg("Profile updated successfully.");
    } catch (err) {
      setProfileErr(err.message || "Failed to update profile.");
    } finally {
      setProfileSaving(false);
    }
  }

  function handleCancelEdit() {
    setName(user?.name || "");
    setPhone(user?.phone_number || "");
    setProfileErr("");
    setEditingProfile(false);
  }

  async function handleChangePassword(e) {
    e.preventDefault();
    setPwdMsg("");
    setPwdErr("");
    if (!currentPassword || newPassword.length < 6) {
      setPwdErr("Enter your current password and a new password (min 6 characters).");
      return;
    }
    if (newPassword !== confirmPassword) {
      setPwdErr("New password and confirmation do not match.");
      return;
    }
    setPwdSaving(true);
    try {
      const res = await changeMyPassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setPwdMsg(res.message || "Password changed successfully.");
    } catch (err) {
      setPwdErr(err.message || "Failed to change password.");
    } finally {
      setPwdSaving(false);
    }
  }

  async function handleRequestEmailChange(e) {
    e.preventDefault();
    setEmailMsg("");
    setEmailErr("");
    setDevTokenHint("");
    if (!newEmail.trim() || !emailPassword) {
      setEmailErr("Please provide the new email address and your current password.");
      return;
    }
    setEmailSaving(true);
    try {
      const res = await requestEmailChange({
        new_email: newEmail.trim(),
        current_password: emailPassword,
      });
      setEmailMsg(res.message);
      setEmailPassword("");
      if (res.verification_token_dev) {
        setDevTokenHint(res.verification_token_dev);
        setVerifyToken(res.verification_token_dev);
      }
      updateUser({ ...user, pending_email: res.pending_email });
    } catch (err) {
      setEmailErr(err.message || "Failed to request email change.");
    } finally {
      setEmailSaving(false);
    }
  }

  async function handleVerifyEmail(e) {
    e.preventDefault();
    setEmailMsg("");
    setEmailErr("");
    if (!verifyToken.trim()) {
      setEmailErr("Please enter the verification token.");
      return;
    }
    setEmailSaving(true);
    try {
      const updated = await verifyEmailChange(verifyToken.trim());
      updateUser(updated);
      setNewEmail("");
      setVerifyToken("");
      setDevTokenHint("");
      setEmailMsg("Email address verified and updated successfully.");
    } catch (err) {
      setEmailErr(err.message || "Verification failed.");
    } finally {
      setEmailSaving(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Settings &amp; Account Profile</h1>
          <p>
            Edit your personal details, change your password, verify a new email
            address, and check system status.
          </p>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 20 }}>
        <div
          className="card-header"
          style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
        >
          <h2>Authenticated Account</h2>
          {!editingProfile && (
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => {
                setProfileMsg("");
                setProfileErr("");
                setEditingProfile(true);
              }}
            >
              Edit Profile
            </button>
          )}
        </div>
        <div className="card-body">
          {profileMsg && <div className="alert alert-success">{profileMsg}</div>}
          {profileErr && <div className="alert alert-error">{profileErr}</div>}

          {!editingProfile ? (
            <div className="detail-grid">
              <div>
                <div className="detail-item-label">Full Name</div>
                <div className="detail-item-value">{user?.name}</div>
              </div>
              <div>
                <div className="detail-item-label">Email Address</div>
                <div className="detail-item-value">
                  {user?.email}
                  {user?.pending_email && (
                    <div style={{ fontSize: 12, color: "#b45309", marginTop: 2 }}>
                      Pending verification: {user.pending_email}
                    </div>
                  )}
                </div>
              </div>
              <div>
                <div className="detail-item-label">Phone Number</div>
                <div className="detail-item-value">
                  {user?.phone_number || "Not provided"}
                </div>
              </div>
              <div>
                <div className="detail-item-label">Assigned Role (Read-only)</div>
                <div className="detail-item-value">{user?.role}</div>
              </div>
              <div>
                <div className="detail-item-label">School Data Scope (Read-only)</div>
                <div className="detail-item-value">
                  {user?.school_name
                    ? `${user.school_name} (School ID #${user.school_id})`
                    : user?.role === "System Administrator"
                    ? "System Administrator (Technical Owner)"
                    : "Platform Admin (All Participating Schools)"}
                </div>
              </div>
              <div>
                <div className="detail-item-label">Account Created</div>
                <div className="detail-item-value">
                  {formatDateTime(user?.created_at)}
                </div>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSaveProfile} style={{ maxWidth: 540 }}>
              <div className="form-group">
                <label htmlFor="profile-name">Full Name</label>
                <input
                  id="profile-name"
                  type="text"
                  className="form-control"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                  minLength={2}
                />
              </div>
              <div className="form-group">
                <label htmlFor="profile-phone">Phone Number</label>
                <input
                  id="profile-phone"
                  type="text"
                  className="form-control"
                  placeholder="e.g. +91 98765 43210"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                />
              </div>
              <div className="form-group">
                <label>Role &amp; School (Managed by administrators only)</label>
                <input
                  type="text"
                  className="form-control"
                  value={`${user?.role}${user?.school_name ? ` — ${user.school_name}` : ""}`}
                  disabled
                />
              </div>
              <div style={{ display: "flex", gap: 10 }}>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={profileSaving}
                >
                  {profileSaving ? "Saving..." : "Save Changes"}
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={handleCancelEdit}
                  disabled={profileSaving}
                >
                  Cancel
                </button>
              </div>
            </form>
          )}
        </div>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))",
          gap: 20,
          marginBottom: 20,
        }}
      >
        <div className="card">
          <div className="card-header">
            <h2>Change Password</h2>
          </div>
          <div className="card-body">
            {pwdMsg && <div className="alert alert-success">{pwdMsg}</div>}
            {pwdErr && <div className="alert alert-error">{pwdErr}</div>}
            <form onSubmit={handleChangePassword}>
              <div className="form-group">
                <label htmlFor="cur-pwd">Current Password</label>
                <input
                  id="cur-pwd"
                  type="password"
                  className="form-control"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  required
                />
              </div>
              <div className="form-group">
                <label htmlFor="new-pwd">New Password (min 6 chars)</label>
                <input
                  id="new-pwd"
                  type="password"
                  className="form-control"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                  minLength={6}
                />
              </div>
              <div className="form-group">
                <label htmlFor="conf-pwd">Confirm New Password</label>
                <input
                  id="conf-pwd"
                  type="password"
                  className="form-control"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                />
              </div>
              <button type="submit" className="btn btn-primary" disabled={pwdSaving}>
                {pwdSaving ? "Updating..." : "Update Password"}
              </button>
            </form>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h2>Change Email Address (Verified)</h2>
          </div>
          <div className="card-body">
            {emailMsg && <div className="alert alert-success">{emailMsg}</div>}
            {emailErr && <div className="alert alert-error">{emailErr}</div>}
            {devTokenHint && (
              <div className="alert alert-info" style={{ fontSize: 12 }}>
                Local dev mode (no SMTP configured) verification token:{" "}
                <strong>{devTokenHint}</strong>
              </div>
            )}
            <form onSubmit={handleRequestEmailChange} style={{ marginBottom: 16 }}>
              <div className="form-group">
                <label htmlFor="new-email">New Email Address</label>
                <input
                  id="new-email"
                  type="email"
                  className="form-control"
                  placeholder="new.email@school.edu.in"
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                  required
                />
              </div>
              <div className="form-group">
                <label htmlFor="email-cur-pwd">Confirm Current Password</label>
                <input
                  id="email-cur-pwd"
                  type="password"
                  className="form-control"
                  value={emailPassword}
                  onChange={(e) => setEmailPassword(e.target.value)}
                  required
                />
              </div>
              <button type="submit" className="btn btn-secondary" disabled={emailSaving}>
                Request Verification Token
              </button>
            </form>

            {(user?.pending_email || devTokenHint) && (
              <form
                onSubmit={handleVerifyEmail}
                style={{ borderTop: "1px solid #e2e8f0", paddingTop: 12 }}
              >
                <div className="form-group">
                  <label htmlFor="verify-token">Verification Token</label>
                  <input
                    id="verify-token"
                    type="text"
                    className="form-control"
                    placeholder="Paste verification token"
                    value={verifyToken}
                    onChange={(e) => setVerifyToken(e.target.value)}
                    required
                  />
                </div>
                <button type="submit" className="btn btn-primary" disabled={emailSaving}>
                  Verify &amp; Save Email
                </button>
              </form>
            )}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2>System &amp; Database Status</h2>
        </div>
        <div className="card-body">
          {healthError ? (
            <div className="alert alert-error">{healthError}</div>
          ) : !health ? (
            <div>Checking backend connection...</div>
          ) : (
            <div className="detail-grid">
              <div>
                <div className="detail-item-label">API Service</div>
                <div className="detail-item-value">{health.service}</div>
              </div>
              <div>
                <div className="detail-item-label">API Status</div>
                <div className="detail-item-value">{health.status}</div>
              </div>
              <div>
                <div className="detail-item-label">Database Dialect</div>
                <div className="detail-item-value">
                  {health.database?.dialect || "Unknown"}
                </div>
              </div>
              <div>
                <div className="detail-item-label">Database Connection</div>
                <div className="detail-item-value">
                  {health.database?.connected
                    ? `Connected (${health.database?.detail})`
                    : `Disconnected (${health.database?.detail})`}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
