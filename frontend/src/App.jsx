import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import DashboardLayout from "./components/DashboardLayout";
import ProtectedRoute from "./components/ProtectedRoute";
import {
  AuthProvider,
  getDashboardPathForRole,
  useAuth,
} from "./context/AuthContext";
import LoginPage from "./pages/LoginPage";
import SettingsPage from "./pages/SettingsPage";
import UploadPaperPage from "./pages/UploadPaperPage";
import UploadedPapersPage from "./pages/UploadedPapersPage";
import HodDashboard from "./pages/hod/HodDashboard";
import HodReviewQueuePage from "./pages/hod/HodReviewQueuePage";
import ManageSchoolsPage from "./pages/platformAdmin/ManageSchoolsPage";
import PlatformAdminDashboard from "./pages/platformAdmin/PlatformAdminDashboard";
import PlatformUsersPage from "./pages/platformAdmin/PlatformUsersPage";
import SchoolSharingPage from "./pages/platformAdmin/SchoolSharingPage";
import SchoolAdminDashboard from "./pages/schoolAdmin/SchoolAdminDashboard";
import SchoolUsersPage from "./pages/schoolAdmin/SchoolUsersPage";
import ActivityLogsPage from "./pages/shared/ActivityLogsPage";
import DuplicateDetectionPage from "./pages/shared/DuplicateDetectionPage";
import QuestionBankPage from "./pages/shared/QuestionBankPage";
import ReviewExtractedQuestionsPage from "./pages/teacher/ReviewExtractedQuestionsPage";
import ExtractionResultsPage from "./pages/teacher/ExtractionResultsPage";
import TeacherDashboard from "./pages/teacher/TeacherDashboard";

function RootRedirect() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="center-screen">
        <div className="spinner" />
        <div>Loading application...</div>
      </div>
    );
  }
  return (
    <Navigate
      to={user ? getDashboardPathForRole(user.role) : "/login"}
      replace
    />
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/" element={<RootRedirect />} />

          <Route
            element={
              <ProtectedRoute>
                <DashboardLayout />
              </ProtectedRoute>
            }
          >
            {/* 1. PLATFORM ADMIN DASHBOARD & ROUTES */}
            <Route
              path="/platform-admin"
              element={
                <ProtectedRoute allowedRoles={["Platform Admin"]}>
                  <PlatformAdminDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/platform-admin/schools"
              element={
                <ProtectedRoute allowedRoles={["Platform Admin"]}>
                  <ManageSchoolsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/platform-admin/users"
              element={
                <ProtectedRoute allowedRoles={["Platform Admin"]}>
                  <PlatformUsersPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/platform-admin/papers"
              element={
                <ProtectedRoute allowedRoles={["Platform Admin"]}>
                  <UploadedPapersPage
                    pageTitle="All Uploaded Question Papers"
                    pageDescription="Monitor question papers uploaded across all participating schools."
                  />
                </ProtectedRoute>
              }
            />
            <Route
              path="/platform-admin/extractions/:paperId"
              element={
                <ProtectedRoute allowedRoles={["Platform Admin"]}>
                  <ExtractionResultsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/platform-admin/sharing"
              element={
                <ProtectedRoute allowedRoles={["Platform Admin"]}>
                  <SchoolSharingPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/platform-admin/activity"
              element={
                <ProtectedRoute allowedRoles={["Platform Admin"]}>
                  <ActivityLogsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/platform-admin/settings"
              element={
                <ProtectedRoute allowedRoles={["Platform Admin"]}>
                  <SettingsPage />
                </ProtectedRoute>
              }
            />

            {/* 2. SCHOOL ADMIN DASHBOARD & ROUTES */}
            <Route
              path="/school-admin"
              element={
                <ProtectedRoute allowedRoles={["School Admin"]}>
                  <SchoolAdminDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/school-admin/users"
              element={
                <ProtectedRoute allowedRoles={["School Admin"]}>
                  <SchoolUsersPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/school-admin/papers"
              element={
                <ProtectedRoute allowedRoles={["School Admin"]}>
                  <UploadedPapersPage
                    pageTitle="School Uploaded Question Papers"
                    pageDescription="View and monitor question papers uploaded by your school."
                  />
                </ProtectedRoute>
              }
            />
            <Route
              path="/school-admin/activity"
              element={
                <ProtectedRoute allowedRoles={["School Admin"]}>
                  <ActivityLogsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/school-admin/settings"
              element={
                <ProtectedRoute allowedRoles={["School Admin"]}>
                  <SettingsPage />
                </ProtectedRoute>
              }
            />

            {/* 3. TEACHER DASHBOARD & ROUTES */}
            <Route
              path="/teacher"
              element={
                <ProtectedRoute allowedRoles={["Teacher"]}>
                  <TeacherDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/teacher/upload"
              element={
                <ProtectedRoute allowedRoles={["Teacher"]}>
                  <UploadPaperPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/teacher/my-papers"
              element={
                <ProtectedRoute allowedRoles={["Teacher"]}>
                  <UploadedPapersPage
                    mineOnly={true}
                    pageTitle="My Uploaded Papers &amp; Processing Status"
                    pageDescription="Track all question papers you uploaded and monitor their digitisation status."
                  />
                </ProtectedRoute>
              }
            />
            <Route
              path="/teacher/extractions"
              element={
                <ProtectedRoute allowedRoles={["Teacher"]}>
                  <ExtractionResultsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/teacher/extractions/:paperId"
              element={
                <ProtectedRoute allowedRoles={["Teacher"]}>
                  <ExtractionResultsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/teacher/review-questions"
              element={
                <ProtectedRoute allowedRoles={["Teacher"]}>
                  <ReviewExtractedQuestionsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/teacher/duplicates"
              element={
                <ProtectedRoute allowedRoles={["Teacher"]}>
                  <DuplicateDetectionPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/teacher/question-bank"
              element={
                <ProtectedRoute allowedRoles={["Teacher"]}>
                  <QuestionBankPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/teacher/settings"
              element={
                <ProtectedRoute allowedRoles={["Teacher"]}>
                  <SettingsPage />
                </ProtectedRoute>
              }
            />

            {/* 4. HOD DASHBOARD & ROUTES */}
            <Route
              path="/hod"
              element={
                <ProtectedRoute allowedRoles={["HOD"]}>
                  <HodDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/hod/pending-reviews"
              element={
                <ProtectedRoute allowedRoles={["HOD"]}>
                  <HodReviewQueuePage
                    statusFilter="Submitted"
                    title="Pending Reviews"
                    description="Review questions submitted by teachers and approve or reject them with comments."
                  />
                </ProtectedRoute>
              }
            />
            <Route
              path="/hod/duplicates"
              element={
                <ProtectedRoute allowedRoles={["HOD"]}>
                  <DuplicateDetectionPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/hod/approved-questions"
              element={
                <ProtectedRoute allowedRoles={["HOD"]}>
                  <HodReviewQueuePage
                    statusFilter="Approved"
                    title="Approved Questions"
                    description="Questions approved by the HOD for the department Question Bank."
                  />
                </ProtectedRoute>
              }
            />
            <Route
              path="/hod/rejected-questions"
              element={
                <ProtectedRoute allowedRoles={["HOD"]}>
                  <HodReviewQueuePage
                    statusFilter="Rejected"
                    title="Rejected Questions"
                    description="Questions returned with HOD review comments for correction."
                  />
                </ProtectedRoute>
              }
            />
            <Route
              path="/hod/question-bank"
              element={
                <ProtectedRoute allowedRoles={["HOD"]}>
                  <QuestionBankPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/hod/extractions/:paperId"
              element={
                <ProtectedRoute allowedRoles={["HOD"]}>
                  <ExtractionResultsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/hod/settings"
              element={
                <ProtectedRoute allowedRoles={["HOD"]}>
                  <SettingsPage />
                </ProtectedRoute>
              }
            />
          </Route>

          <Route path="*" element={<RootRedirect />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
