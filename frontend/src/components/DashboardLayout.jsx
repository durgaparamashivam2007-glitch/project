import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const ROLE_SIDEBAR_MENUS = {
  "System Administrator": [
    { label: "System Overview", to: "/sysadmin", end: true },
    { label: "Issue Management", to: "/sysadmin/issues" },
    { label: "Feedback Management", to: "/sysadmin/feedback" },
    { label: "Platform Updates", to: "/sysadmin/announcements" },
    { label: "System Monitoring", to: "/sysadmin/monitoring" },
    { label: "Settings", to: "/sysadmin/settings" },
  ],
  "Platform Admin": [
    { label: "Platform Overview", to: "/platform-admin", end: true },
    { label: "Manage Schools", to: "/platform-admin/schools" },
    { label: "Manage Platform Users", to: "/platform-admin/users" },
    { label: "All Uploaded Papers", to: "/platform-admin/papers" },
    { label: "Question Sharing", to: "/platform-admin/sharing" },
    { label: "Platform Activity Logs", to: "/platform-admin/activity" },
    { label: "Report an Issue", to: "/platform-admin/report-issue" },
    { label: "Send Feedback", to: "/platform-admin/feedback" },
    { label: "System Updates", to: "/platform-admin/updates" },
    { label: "Settings", to: "/platform-admin/settings" },
  ],
  "School Admin": [
    { label: "School Overview", to: "/school-admin", end: true },
    { label: "Class & Group Management", to: "/school-admin/groups" },
    { label: "Teachers & HODs", to: "/school-admin/users" },
    { label: "School Uploaded Papers", to: "/school-admin/papers" },
    { label: "School Activity Logs", to: "/school-admin/activity" },
    { label: "Settings", to: "/school-admin/settings" },
  ],
  Teacher: [
    { label: "Teacher Overview", to: "/teacher", end: true },
    { label: "Syllabus Management", to: "/teacher/syllabus" },
    { label: "Blueprints", to: "/teacher/blueprints" },
    { label: "Upload Question Paper", to: "/teacher/upload" },
    { label: "Create New Question Paper", to: "/teacher/create-paper" },
    { label: "My Uploaded Papers", to: "/teacher/my-papers" },
    { label: "Extraction Results", to: "/teacher/extractions" },
    { label: "Verify Digitised Questions", to: "/teacher/review-questions" },
    { label: "Duplicate Detection", to: "/teacher/duplicates" },
    { label: "Approved Question Bank", to: "/teacher/question-bank" },
    { label: "Model Examination Papers", to: "/teacher/model-papers" },
    { label: "Settings", to: "/teacher/settings" },
  ],
  HOD: [
    { label: "HOD Overview", to: "/hod", end: true },
    { label: "Question Paper Approvals", to: "/hod/paper-approvals" },
    { label: "Model Examination Papers", to: "/hod/model-papers" },
    { label: "Duplicate Detection", to: "/hod/duplicates" },
    { label: "Question Bank", to: "/hod/question-bank" },
    { label: "Settings", to: "/hod/settings" },
  ],
};

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const navItems = ROLE_SIDEBAR_MENUS[user?.role] || [];

  function handleLogout() {
    logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="app-shell">
      <div
        className={`sidebar-backdrop ${sidebarOpen ? "open" : ""}`}
        onClick={() => setSidebarOpen(false)}
      />

      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
        <div className="sidebar-brand">
          <div className="brand-crest" style={{ width: 38, height: 38 }}>
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
              <path
                d="M12 3L2 8l10 5 10-5-10-5zM4 11.5v5.5c0 1.66 3.58 3 8 3s8-1.34 8-3v-5.5"
                stroke="#93C5FD"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </div>
          <div className="sidebar-brand-text">
            <h2>PS 07 Governance</h2>
            <span>{user?.role || "Portal"}</span>
          </div>
        </div>

        <nav className="sidebar-nav" aria-label={`${user?.role} Navigation`}>
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={Boolean(item.end)}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `nav-item ${isActive ? "active" : ""}`
              }
            >
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <button
            type="button"
            className="nav-item nav-logout"
            onClick={handleLogout}
          >
            <span>Logout</span>
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="mobile-menu-btn"
              onClick={() => setSidebarOpen((prev) => !prev)}
            >
              Menu
            </button>
            <div className="topbar-scope">
              Board Question Paper Digitisation &amp; Academic Content Governance
            </div>
          </div>

          <div className="topbar-user">
            <div className="user-meta">
              <div className="user-name">{user?.name}</div>
              <div className="user-sub">
                {user?.school_name ||
                  (user?.role === "System Administrator"
                    ? "Website Owner & Technical Administration"
                    : "All Participating Schools (Platform Scope)")}
              </div>
            </div>
            <span className="role-badge">{user?.role}</span>
          </div>
        </header>

        <main className="page-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
