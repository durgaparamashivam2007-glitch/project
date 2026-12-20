import React, { useEffect, useState } from "react";
import { formatDateTime } from "../components/PaperDetailsModal";
import { useAuth } from "../context/AuthContext";
import { fetchHealthStatus } from "../services/api";

export default function SettingsPage() {
  const { user } = useAuth();
  const [health, setHealth] = useState(null);
  const [healthError, setHealthError] = useState("");

  useEffect(() => {
    fetchHealthStatus()
      .then((res) => setHealth(res))
      .catch((err) =>
        setHealthError(err.message || "Unable to reach backend health endpoint.")
      );
  }, []);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Settings &amp; Account Profile</h1>
          <p>
            Review your authenticated session details, school data isolation
            scope, and backend connection status.
          </p>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <h2>Authenticated Account</h2>
        </div>
        <div className="card-body">
          <div className="detail-grid">
            <div>
              <div className="detail-item-label">Full Name</div>
              <div className="detail-item-value">{user?.name}</div>
            </div>
            <div>
              <div className="detail-item-label">Email Address</div>
              <div className="detail-item-value">{user?.email}</div>
            </div>
            <div>
              <div className="detail-item-label">Assigned Role</div>
              <div className="detail-item-value">{user?.role}</div>
            </div>
            <div>
              <div className="detail-item-label">School Data Scope</div>
              <div className="detail-item-value">
                {user?.school_name
                  ? `${user.school_name} (School ID #${user.school_id})`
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
