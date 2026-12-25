import React, { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { getDashboardPathForRole, useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();

  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (user) {
    return <Navigate to={getDashboardPathForRole(user.role)} replace />;
  }

  function validateForm() {
    const errors = {};
    if (!identifier.trim()) {
      errors.identifier = "Please enter your Email ID or Username.";
    }
    if (!password) {
      errors.password = "Please enter your password.";
    } else if (password.length < 6) {
      errors.password = "Password must be at least 6 characters.";
    }
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setServerError("");

    if (!validateForm()) {
      return;
    }

    setSubmitting(true);
    try {
      const authenticatedUser = await login(identifier.trim(), password);
      navigate(getDashboardPathForRole(authenticatedUser.role), {
        replace: true,
      });
    } catch (err) {
      setServerError(
        err.message || "Unable to sign in. Please check your credentials."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="login-page">
      <section className="login-brand-panel">
        <div className="brand-header">
          <div className="brand-crest">
            <svg width="26" height="26" viewBox="0 0 24 24" fill="none">
              <path
                d="M12 3L2 8l10 5 10-5-10-5zM4 11.5v5.5c0 1.66 3.58 3 8 3s8-1.34 8-3v-5.5"
                stroke="#93C5FD"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </div>
          <div>
            <div className="brand-code">Project PS 07</div>
            <div className="brand-title">Academic Content Governance</div>
          </div>
        </div>

        <div className="brand-hero">
          <h1>Board Question Paper Digitisation &amp; Governance Portal</h1>
          <p>
            A secure, school-isolated academic platform for digitising,
            validating, and governing Tamil Nadu State Board question papers.
          </p>
          <div className="scope-pills">
            <span className="scope-pill">
              Tamil Nadu State Board (Samacheer Kalvi)
            </span>
            <span className="scope-pill">Class 10 &amp; Class 12</span>
            <span className="scope-pill">English Medium</span>
            <span className="scope-pill">Up to 3 Participating Schools</span>
          </div>
        </div>

        <div className="brand-footer">
          Day 1 Foundation • Role-Based Authentication &amp; Validated Paper
          Ingestion
        </div>
      </section>

      <section className="login-form-panel">
        <div className="login-card">
          <h2>Sign in to Portal</h2>
          <p className="login-subtitle">
            Enter your institutional email ID or username to access your
            dashboard.
          </p>

          {serverError && (
            <div className="alert alert-error" role="alert">
              {serverError}
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate>
            <div className="form-group">
              <label htmlFor="identifier">Email ID / Username</label>
              <input
                id="identifier"
                name="identifier"
                type="text"
                className="form-control"
                placeholder="e.g. teacher@school.edu.in"
                value={identifier}
                onChange={(e) => {
                  setIdentifier(e.target.value);
                  if (fieldErrors.identifier) {
                    setFieldErrors((prev) => ({ ...prev, identifier: "" }));
                  }
                }}
                disabled={submitting}
                autoComplete="username"
              />
              {fieldErrors.identifier && (
                <div className="field-error">{fieldErrors.identifier}</div>
              )}
            </div>

            <div className="form-group">
              <label htmlFor="password">Password</label>
              <div className="password-wrapper">
                <input
                  id="password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  className="form-control"
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    if (fieldErrors.password) {
                      setFieldErrors((prev) => ({ ...prev, password: "" }));
                    }
                  }}
                  disabled={submitting}
                  autoComplete="current-password"
                />
                <button
                  type="button"
                  className="password-toggle"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? "Hide" : "Show"}
                </button>
              </div>
              {fieldErrors.password && (
                <div className="field-error">{fieldErrors.password}</div>
              )}
            </div>

            <button
              type="submit"
              className="btn btn-primary btn-block"
              disabled={submitting}
            >
              {submitting ? (
                <>
                  <span className="spinner spinner-sm" />
                  <span>Signing in...</span>
                </>
              ) : (
                "Login"
              )}
            </button>
          </form>

          <div className="role-chips" aria-label="Supported Roles">
            <span className="role-chip">System Administrator</span>
            <span className="role-chip">Platform Admin</span>
            <span className="role-chip">School Admin</span>
            <span className="role-chip">Teacher</span>
            <span className="role-chip">HOD</span>
          </div>
        </div>
      </section>
    </div>
  );
}
